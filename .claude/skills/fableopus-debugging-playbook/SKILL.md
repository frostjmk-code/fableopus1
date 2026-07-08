---
name: fableopus-debugging-playbook
description: >-
  Symptom-to-triage playbook for Claude-API / LLM-agent failures in this repo. Load when you see:
  HTTP 400/401/403/404/429/529 from the API; errors mentioning budget_tokens, temperature/top_p/top_k,
  or assistant prefill; usage.cache_read_input_tokens == 0 on repeated requests; a tool loop that never
  terminates; truncated output or stop_reason "max_tokens"; stop_reason "model_context_window_exceeded"
  or "refusal"; or a model-dependent test that passes sometimes and fails sometimes. Do NOT load for
  API parameter reference or model selection (see claude-agents-reference), environment/bootstrap
  failures like uv or import errors (see fableopus-build-and-env), or designing statistically valid
  evals (see fableopus-evidence-and-methodology).
---

# Debugging playbook: symptom → triage for LLM-agent failures

Charter document (2026-07-07). **This repo has no incidents yet** — every row below is seeded from
official Claude API documentation ([API-DOC], cache date 2026-06-24), commands executed in this
container class ([VERIFIED 2026-07-07], `anthropic` 0.116.0, Python 3.11.15), or general engineering
practice ([GENERAL]). Nothing here is project experience. When a real incident occurs: record it via
the `fableopus-decision-log` protocol, then promote the lesson into this table via
`fableopus-change-control`.

All API numbers (prices, context windows, cache minimums, model IDs) live in
`claude-agents-reference` — this playbook names the *fields and commands to check*, not the numbers.

**Gate note:** several fixes below change request params or client policy (retry counts,
timeouts, `max_tokens`). Applying such a fix as a lasting change is `CC-BEHAVIOR` — gate it
via `fableopus-change-control`; adopting retry tuning additionally carries the pre-adoption
measurement obligations of `fableopus-reliability-campaign` §M (item 4). Triage freely;
merge through the gates.

## Triage protocol — first 60 seconds

Before hypothesizing, capture the evidence. Run in the failing code path:

```python
try:
    response = client.messages.create(...)
    print(response.stop_reason, response.usage)      # always inspect both
    print(response._request_id)                      # log for Anthropic support; public despite the underscore  [API-DOC]
except anthropic.APIStatusError as e:
    print(type(e).__name__, e.status_code, e.message)  # typed class + status + server message  [API-DOC]
```

1. Exceptions carry the diagnosis: the typed class gives the status, `e.message` names the offending
   parameter, `e.type` gives the API error type (`rate_limit_error` vs `overloaded_error`, both distinct). [API-DOC]
2. HTTP 200 does not mean success: check `stop_reason` before reading `content` (`refusal`,
   `max_tokens`, `model_context_window_exceeded` all return 200). [API-DOC]
3. Never string-match error messages to branch — catch typed exceptions most-specific-first
   (`anthropic.NotFoundError` → `RateLimitError` → `APIStatusError` → `APIConnectionError`).
   All these classes exist in `anthropic` 0.116.0. [VERIFIED 2026-07-07]

## Master symptom table

| Symptom | Most likely causes | Section | Source |
|---|---|---|---|
| HTTP 400 `invalid_request_error` | Removed params (`budget_tokens`, sampling), assistant prefill, malformed `messages`, Fable-5 retention | §400 | [API-DOC] |
| HTTP 401 `authentication_error` | No credential resolved, both key+token set, OAuth token on wrong header | §401 | [API-DOC] |
| HTTP 404 `not_found_error` | Model-ID typo, invented date suffix, retired model, wrong `ANTHROPIC_BASE_URL` | §404 | [API-DOC] |
| HTTP 429 / 529 | Rate limit (RPM/TPM/TPD) vs service overload | §429 | [API-DOC] |
| `cache_read_input_tokens == 0` on repeats | Silent prefix invalidator, prefix below cacheable minimum | §cache | [API-DOC] |
| Tool loop never terminates | Missing `pause_turn` branch, mismatched `tool_use_id`s, split tool results | §loop | [API-DOC] |
| Output cut off mid-thought | `max_tokens` cap vs client-side streaming guard | §trunc | [API-DOC]+[VERIFIED 2026-07-07] |
| `model_context_window_exceeded` | Prompt too large — distinct from output cap | §ctx | [API-DOC] |
| `stop_reason == "refusal"` | Safety classifier or model decline — not an error | §refusal | [API-DOC] |
| Test passes sometimes, fails sometimes | Nondeterministic model output judged by a single run | §flaky | [GENERAL] |

## §400 — HTTP 400 invalid_request_error

Non-retryable: the request is wrong; retrying identical bytes returns identical 400s. [API-DOC]

**Discriminating experiment:** print `e.message` — the server names the offending parameter. Then
bisect: remove the named parameter (or halve the request) and re-send. [GENERAL]

| Sub-cause | Check | Fix | Source |
|---|---|---|---|
| `budget_tokens` on Opus 4.7/4.8, Sonnet 5, Fable 5 | grep the payload for `"budget_tokens"` | `thinking={"type": "adaptive"}`; depth via `output_config.effort` | [API-DOC] |
| `thinking: {"type": "disabled"}` on Fable 5 | payload has explicit `thinking` disabled + `model` is `claude-fable-5` | Omit the `thinking` param entirely (disabled is accepted on Opus 4.7/4.8) | [API-DOC] |
| Sampling params (`temperature`/`top_p`/`top_k`) | grep payload; removed on Opus 4.7/4.8/Fable 5; non-default values rejected on Sonnet 5 | Delete the parameter; steer via prompting | [API-DOC] |
| Assistant prefill (last message has `role: "assistant"`) | `messages[-1]["role"] == "assistant"` — 400s on 4.6+ models | Use structured outputs: `output_config={"format": {...}}` or `client.messages.parse(...)` | [API-DOC] |
| Malformed `messages` | First message not `user`; empty array; a `tool_use` id lacking a matching `tool_result` | Fix the transcript shape (see §loop for the id check) | [API-DOC] |
| `budget_tokens >= max_tokens` (older models only) | compare the two values in the payload | Only relevant if pinned to a pre-4.7 model | [API-DOC] |
| Every Fable 5 request 400s, payload looks valid | Same request succeeds on `claude-opus-4-8`? Then it is the org, not the payload | Fable 5 requires 30-day data retention; ZDR orgs get blanket 400s — check org retention config | [API-DOC] |

```bash
# Payload grep for the three most common 400 triggers (run against your logged request JSON):
grep -nE '"budget_tokens"|"temperature"|"top_p"|"top_k"' request.json   # [GENERAL]
python3 -c "import json,sys; m=json.load(open('request.json'))['messages']; print('last role:', m[-1]['role'], '| first role:', m[0]['role'])"
```

## §401 — authentication_error and the key-resolution order

The SDK resolves credentials in order, first match wins:
`ANTHROPIC_API_KEY` → `ANTHROPIC_AUTH_TOKEN` → `ANTHROPIC_PROFILE`-selected or active OAuth profile
(`ant auth login`) → Workload Identity Federation env vars → default profile on disk. [API-DOC]
An unset `ANTHROPIC_API_KEY` therefore does NOT mean "no credentials" — and a stale exported key
silently shadows every profile. [API-DOC]

**Discriminating experiment** — find out which source actually won:

```bash
env | grep -o '^ANTHROPIC[A-Z_]*' | sort            # which ANTHROPIC_* vars are in play  [VERIFIED 2026-07-07]
uv run python -c "import anthropic; c = anthropic.Anthropic(); print('api_key resolved:', c.api_key is not None, '| auth_token resolved:', c.auth_token is not None)"
```

[VERIFIED 2026-07-07] With no env credentials, `anthropic.Anthropic()` in 0.116.0 constructs
successfully with `api_key` and `auth_token` both `None` — **the constructor not raising proves
nothing**; the 401 surfaces at request time.

| Sub-cause | Check | Fix | Source |
|---|---|---|---|
| No credential from any source | Both attrs `None` above and no `ant` profile (`ant auth status` where the CLI exists — not installed in this container [VERIFIED 2026-07-07]) | Export `ANTHROPIC_API_KEY` or run `ant auth login`; key handling policy: `fableopus-build-and-env` | [API-DOC] |
| Both `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` set | `env` grep shows both | SDK sends both headers and the API rejects — `unset` one (truly unset; `=""` still wins its slot) | [API-DOC] |
| OAuth token on the wrong header (raw HTTP) | curl uses `x-api-key:` with an OAuth token | Use `Authorization: Bearer <token>` plus header `anthropic-beta: oauth-2025-04-20` | [API-DOC] |
| Revoked/deleted key | Same key 401s from a clean shell too | Rotate the key in the Console | [API-DOC] |

Related: 403 `permission_error` = the key authenticated but lacks access (model/feature/org
restriction) — a different failure than 401; check `e.type` (`billing_error` vs `permission_error`). [API-DOC]

## §404 — not_found_error: model IDs and endpoints

| Sub-cause | Discriminating experiment | Fix | Source |
|---|---|---|---|
| Typo (`claude-sonnet-4.6` vs `claude-sonnet-4-6`) | Compare against the model table in `claude-agents-reference` | Copy the exact ID; never construct one | [API-DOC] |
| Invented date suffix (`claude-opus-4-8-20260101`) | Does the ID end in a date you appended? Current IDs are complete without suffixes | Strip the suffix | [API-DOC] |
| Retired/deprecated model | `client.models.retrieve("<id>")` → `anthropic.NotFoundError` confirms the ID; success returns live metadata | Migrate per `claude-agents-reference` | [API-DOC] |
| Wrong endpoint / base URL | `echo $ANTHROPIC_BASE_URL` — set in this container class [VERIFIED 2026-07-07]; a bad override 404s every request regardless of model | Unset or correct the override | [GENERAL] |

```python
# One call separates "bad model ID" from "bad endpoint": retrieve succeeds only if BOTH are right.
client.models.retrieve("claude-opus-4-8")   # NotFoundError -> bad ID or base URL; then curl the base URL directly  [API-DOC]
```

## §429 / §529 — rate limit vs overload

Both are retryable; the SDK auto-retries 408/429/5xx and connection errors with exponential backoff,
default `max_retries=2`. If you see these exceptions at all, the retries were already exhausted. [API-DOC]

**Discriminating experiment** — the two look identical ("requests failing under load") but have
different fixes:

```python
except anthropic.APIStatusError as e:
    print(e.status_code, e.type)                                 # 429/"rate_limit_error" vs 529/"overloaded_error"  [API-DOC]
    print("retry-after:", e.response.headers.get("retry-after"))  # seconds to wait (429)  [API-DOC]
    print({k: v for k, v in e.response.headers.items() if k.startswith("x-ratelimit")})  # which limit: RPM/TPM/TPD  [API-DOC]
```

| Result | Meaning | Fix | Source |
|---|---|---|---|
| 429, `x-ratelimit-remaining-*` near 0 | You exceeded your quota (headers show which one) | Honor `retry-after`; raise `max_retries` via `client.with_options(max_retries=5)` — a lasting retry-policy change is `CC-BEHAVIOR` + `fableopus-reliability-campaign` §M item 4 (gate note above); queue/spread requests; Batches API for non-latency work | [API-DOC] |
| 529 `overloaded_error` | Anthropic capacity, not your quota | Backoff + retry; consider a less-loaded model; check status.anthropic.com | [API-DOC] |
| 500 `api_error` | Anthropic-side fault | Retry with backoff; report `_request_id` if persistent | [API-DOC] |

Do not hand-roll retry loops unless you need behavior beyond the SDK's — and never retry 400/404. [API-DOC]

## §cache — cache_read_input_tokens == 0 on repeated requests

Prompt caching is a byte-exact prefix match; render order is `tools` → `system` → `messages`.
Any byte change invalidates everything after it. [API-DOC]

**Discriminating experiment** — send the same request twice back-to-back and read `usage`:

```python
for i in range(2):
    r = client.messages.create(...)  # identical call
    u = r.usage
    print(i, "created:", u.cache_creation_input_tokens, "read:", u.cache_read_input_tokens, "uncached:", u.input_tokens)
```

| Observation on 2nd request | Diagnosis | Source |
|---|---|---|
| `cache_creation > 0` then `cache_read > 0` | Caching works — the production path must differ from this test; diff the two payloads byte-for-byte | [API-DOC] |
| `cache_creation == 0` on BOTH requests | Prefix below the model's minimum cacheable length (silent, no error) or no `cache_control` breakpoint reaches it — thresholds per model in `claude-agents-reference` | [API-DOC] |
| `cache_creation > 0` both times, `read == 0` | A silent invalidator changes the prefix every request — audit below | [API-DOC] |

Silent-invalidator audit — grep everything feeding `tools`/`system`/pre-breakpoint `messages`: [API-DOC]

```bash
grep -rnE 'datetime\.now|time\.time|uuid4|randomUUID' src/ | grep -v test   # timestamps/IDs in the prefix
grep -rn 'json.dumps' src/ | grep -v sort_keys                              # unsorted serialization
```

Also check: per-user/conditional system sections, varying or reordered tool lists, model switches
(caches are model-scoped). Total prompt = `input_tokens + cache_creation_input_tokens +
cache_read_input_tokens` — judge cache health from the sum, not one field. [API-DOC]

## §loop — tool loop never terminates (or 400s mid-loop)

**Discriminating experiment:** log `stop_reason` on every iteration. The value tells you which bug you have.

| Observation | Diagnosis | Fix | Source |
|---|---|---|---|
| `stop_reason == "tool_use"` forever, same tool repeated | Tool result never actually reaches the model (wrong id, or results dropped) | Assert id match — snippet below | [API-DOC] |
| `stop_reason == "pause_turn"` and loop exits or stalls | Missing `pause_turn` branch (server-side tools hit their iteration limit) | Append `response.content` as the assistant turn and re-send; do NOT inject a "continue" user message | [API-DOC] |
| 400 on the follow-up request | Some `tool_use` id lacks a matching `tool_result`, or results split across several user messages | ALL `tool_result` blocks go in ONE user message, each with the matching `tool_use_id` | [API-DOC] |
| Loop runs but model behaves oddly on tool inputs | Code string-matches serialized JSON input | Parse `block.input` as an object (`json.loads` if raw); never regex the serialization | [API-DOC] |
| No exit condition at all | Loop lacks `end_turn` break / iteration cap | Break on `end_turn`; add `max_iterations` guard | [GENERAL] |

```python
# Invariant check inside the loop — catches the id-mismatch class before the API does:
tool_use_ids = {b.id for b in response.content if b.type == "tool_use"}
result_ids   = {r["tool_use_id"] for r in tool_results}
assert tool_use_ids == result_ids, f"unmatched: {tool_use_ids ^ result_ids}"   # [GENERAL]
```

Canonical loop shape (append full `response.content`, one user message with all results): see
`claude-agents-reference`.

## §trunc — output truncated

Two different mechanisms produce "the output stopped early". **Discriminating experiment:** did any
network request happen?

| Observation | Diagnosis | Fix | Source |
|---|---|---|---|
| `ValueError: Streaming is required for operations that may take longer than 10 minutes` — raised BEFORE any request | Client-side SDK guard on large non-streaming `max_tokens` (fires locally; reproduced with a fake API key) | Use `client.messages.stream(...)` + `stream.get_final_message()` | [VERIFIED 2026-07-07] |
| HTTP 200, `stop_reason == "max_tokens"` | Server enforced your output cap mid-generation | Raise `max_tokens` (stream for large values; changing the configured default is `CC-BEHAVIOR` — gate note above); with adaptive thinking, thinking spend counts against the same cap — leave headroom | [API-DOC] |
| Stream dies mid-response, no `message_stop` event | Connection drop (`anthropic.APIConnectionError`) — partial content is incomplete, not truncated by the model | Retry; treat partials as invalid | [API-DOC] |

Practical rule: stream anything above ~16K output tokens. [API-DOC]

## §ctx — context overflow vs output cap

`model_context_window_exceeded` (input + output hit the model's context window) and `max_tokens`
(your requested output cap) are distinct `stop_reason` values with distinct fixes — handle both. [API-DOC]

```python
if response.stop_reason == "model_context_window_exceeded":
    ...  # prompt too big: compact, trim history, or clear old tool results
elif response.stop_reason == "max_tokens":
    ...  # output cap: raise max_tokens / stream
```

**Discriminating experiment** — measure the prompt with the API's own counter (never tiktoken; it
undercounts Claude tokens): [API-DOC]

```python
n = client.messages.count_tokens(model=MODEL_ID, messages=messages, system=system).input_tokens
print(n)   # compare against the model's context window from claude-agents-reference
```

Counts are model-specific — count against the exact model you call. Mitigations (compaction,
context editing, history trimming): `claude-agents-reference`. [API-DOC]

## §refusal — stop_reason == "refusal"

A refusal is HTTP 200, not an exception. `stop_details` is populated ONLY when `stop_reason` is
`"refusal"` — it is `null` for every other stop reason, so guard before reading it. On Fable 5, a
pre-output refusal has an empty `content` array (unbilled); a mid-stream refusal bills the partial —
discard it. Code that reads `response.content[0]` unconditionally breaks here. [API-DOC]

```python
if response.stop_reason == "refusal":
    d = response.stop_details
    print("category:", d.category if d else None, "| explanation:", getattr(d, "explanation", None))
```

| Category observed | Meaning | Action | Source |
|---|---|---|---|
| `"cyber"` / `"bio"` | Safety classifier (false positives on benign adjacent work happen) | Retry on a fallback model (model-selection guidance: `claude-agents-reference`) | [API-DOC] |
| `"reasoning_extraction"` | Prompt tries to elicit raw chain of thought | Read summarized `thinking` blocks instead | [API-DOC] |
| `None` | Valid state — ordinary model decline | Do not retry the identical prompt; rephrase or surface to the user | [API-DOC] |

## §flaky — model-dependent test passes sometimes, fails sometimes

[GENERAL] The single-run fallacy: one green run does not prove a fix, and one red run does not prove
a regression, when the system under test contains a nondeterministic model. Do not "fix" a flaky
test by re-running until green.

**Discriminating experiment** — separate model nondeterminism from harness bugs:

```bash
for i in $(seq 1 10); do uv run pytest -q tests/test_agent_behavior.py; done   # [GENERAL]
```

| Observation | Diagnosis | Action | Source |
|---|---|---|---|
| Fails at a stable-ish rate (e.g. 2–4/10) | Model output variance; the assertion is too tight for a distribution | Assert properties, not exact strings; set a threshold over N runs — design per `fableopus-evidence-and-methodology` | [GENERAL] |
| Fails 10/10 in isolation but passed in CI once | The earlier pass was the fluke; real regression | Debug as deterministic; check recent diffs | [GENERAL] |
| Passes 10/10 in isolation, fails in the suite | Test-ordering/shared-state bug, not the model | Isolate fixtures; pytest conventions: `fableopus-validation-and-qa` | [GENERAL] |
| Only fails with live API, passes with mocks | Environment/network/rate-limit interference (see §429), or drift between mock and real API shape | Log `_request_id` + status per failure before concluding | [GENERAL] |

Sample sizes, pass@k, and confidence intervals for "is it actually fixed?" are owned by
`fableopus-evidence-and-methodology` — do not eyeball probabilities from 3 runs.

## When NOT to use this skill

| Situation | Go to |
|---|---|
| Looking up API parameters, model IDs, prices, context windows, agent-loop patterns | `claude-agents-reference` |
| `uv`/pip/import/venv failures, missing API key *setup* (vs. resolution debugging) | `fableopus-build-and-env` |
| Designing sample sizes, pass@k, CIs for nondeterministic evals | `fableopus-evidence-and-methodology` |
| Building measurement tooling (token/cost accounting, latency, transcript inspection) | `fableopus-diagnostics-and-tooling` |
| Writing/structuring tests and golden artifacts | `fableopus-validation-and-qa` |
| Recording a resolved incident for posterity | `fableopus-decision-log` |
| Config/flag misbehavior (pydantic-settings, .env) | `fableopus-config-and-flags` |
| Running the app, logging conventions, cost tracking in operation | `fableopus-run-and-operate` |

## Provenance and maintenance

Sources: [API-DOC] rows come from the official Claude API documentation pack (cache date
2026-06-24) whose single home in this repo is `claude-agents-reference`; [VERIFIED 2026-07-07] rows
were executed in this container class (`anthropic` 0.116.0, Python 3.11.15, uv 0.8.17); [GENERAL]
rows are general engineering practice, not project experience. No row is derived from a project
incident — none exist yet (repo created empty 2026-07-07).

What was verified how, on 2026-07-07, in a scratch uv project with `anthropic` 0.116.0 installed:
typed exception classes (`BadRequestError`, `AuthenticationError`, `PermissionDeniedError`,
`NotFoundError`, `RateLimitError`, `InternalServerError`, `APIStatusError`, `APIConnectionError`,
`APITimeoutError`) all present; `Anthropic()` constructs with no credentials (both credential attrs
`None`); the large-`max_tokens` non-streaming call raises the streaming-required `ValueError`
locally before any network I/O; `ant` CLI not installed here; `ANTHROPIC_BASE_URL` is set in this
container class. No live API calls were made — server-side behaviors (400/401/404/429 payloads,
cache counters, stop reasons) are [API-DOC], not re-verified against the live API.

Re-verification one-liners (run inside the project after `uv add anthropic`):

```bash
uv run python -c "import anthropic; print(anthropic.__version__)"                       # SDK version drift
uv run python -c "import anthropic; print(all(hasattr(anthropic, n) for n in ['BadRequestError','NotFoundError','RateLimitError','APIStatusError','APIConnectionError']))"  # exception surface
env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN uv run python -c "import anthropic; c=anthropic.Anthropic(); print(c.api_key is None and c.auth_token is None)"            # deferred credential resolution
uv run python -c "
import anthropic
try:
    anthropic.Anthropic(api_key='sk-ant-fake').messages.create(model='claude-opus-4-8', max_tokens=128000, messages=[{'role':'user','content':'hi'}])
except ValueError as e:
    print('guard intact:', 'Streaming is required' in str(e))
"                                                                                        # client-side streaming guard
env | grep -o '^ANTHROPIC[A-Z_]*' | sort                                                # credential env vars in play
```

If any one-liner's output changes, re-check the affected rows against the current
`claude-agents-reference` before trusting this playbook, and amend via `fableopus-change-control`.
