---
name: claude-agents-reference
description: >
  The single home for Claude API facts in this repo: model IDs and pricing, adaptive
  thinking, effort levels, structured outputs via messages.parse, streaming and
  max_tokens rules, stop_reason handling, the tool-use loop, prompt caching, typed
  error handling, token counting, Batches, and usage/cost math. Load whenever you
  write or review code that calls the Anthropic API (anthropic SDK, messages.create,
  claude-* model strings), debug a 400/429/refusal/cache-miss, or need cost/pricing
  semantics and per-token math. Do NOT load for environment setup (see
  fableopus-build-and-env), running the app (fableopus-run-and-operate), failure triage
  flowcharts (fableopus-debugging-playbook), or computing the dollar cost of an existing
  run/transcript (fableopus-diagnostics-and-tooling).
---

# Claude API & Agents Reference (fableopus1)

All API facts below are **[API-DOC]**: sourced from the official Claude API documentation
pack, **cache date 2026-06-24**. If a request 400s unexpectedly, a price looks wrong, or
this file is older than ~2 months, re-verify against https://platform.claude.com/docs
before trusting it. SDK-surface claims tested in this container against `anthropic` 0.116.0
are marked **[VERIFIED 2026-07-07]**.

## 1. Models and pricing [API-DOC, 2026-06-24]

| Model | ID (exact, no date suffix) | Context | Input $/M | Output $/M |
|---|---|---|---|---|
| Claude Opus 4.8 — **default for new code** | `claude-opus-4-8` | 1M | $5.00 | $25.00 |
| Claude Sonnet 5 | `claude-sonnet-5` | 1M | $3.00 (intro $2.00 through 2026-08-31) | $15.00 (intro $10.00) |
| Claude Haiku 4.5 | `claude-haiku-4-5` | 200K | $1.00 | $5.00 |
| Claude Fable 5 — only on explicit request | `claude-fable-5` | 1M | $10.00 | $50.00 |

Rules:
- Use the exact ID strings above. Never append date suffixes (`claude-opus-4-8-20260101` will 404).
- Default to `claude-opus-4-8` unless the owner names another model. Never silently downgrade for cost.
- Model selection [GENERAL]: Opus 4.8 for the main agent loop and anything intelligence-sensitive;
  Haiku 4.5 for high-volume classification/routing subtasks; Sonnet 5 as a mid-tier when the owner
  opts in; Fable 5 only when explicitly requested (different API behavior: thinking always on,
  `{"type": "disabled"}` 400s — omit the param).
- Prices are volatile — re-verify on drift (see Provenance).

## 2. Request surface: thinking, effort, sampling [API-DOC, 2026-06-24]

Applies to Opus 4.8/4.7, Sonnet 5, Fable 5:

- **Thinking is adaptive-only.** `thinking={"type": "adaptive"}`. Sending
  `{"type": "enabled", "budget_tokens": N}` returns **HTTP 400** — `budget_tokens` is removed.
  On Fable 5, an explicit `{"type": "disabled"}` also 400s; omit the field instead.
- **Reasoning display:** default is `"omitted"` (thinking blocks stream with empty text — looks
  like a long pause). To surface reasoning: `thinking={"type": "adaptive", "display": "summarized"}`.
- **Sampling params removed:** `temperature`, `top_p`, `top_k` return 400 on Opus 4.7/4.8/Fable 5;
  non-default values are rejected on Sonnet 5. Omit them; steer with prompting.
- **Effort:** `output_config={"effort": "low"|"medium"|"high"|"xhigh"|"max"}`. Default `high`.
  Use `xhigh` for coding/agentic work; `low`/`medium` for routine subtasks.

```python
response = client.messages.create(
    model="claude-opus-4-8",
    max_tokens=16000,
    thinking={"type": "adaptive"},
    output_config={"effort": "xhigh"},
    messages=[{"role": "user", "content": "..."}],
)
```

## 3. Output shaping: no prefill, structured outputs [API-DOC, 2026-06-24]

- **Assistant-turn prefill returns 400** on 4.6+ models (a trailing `{"role": "assistant", ...}`
  message). Replace with structured outputs or a system-prompt instruction.
- Top-level `output_format` param is deprecated → use `output_config={"format": {...}}`.
- **Pydantic path (preferred in this Python repo):** `client.messages.parse` exists on
  anthropic 0.116.0 [VERIFIED 2026-07-07].

```python
from pydantic import BaseModel

class Verdict(BaseModel):
    label: str
    confidence: float

resp = client.messages.parse(
    model="claude-opus-4-8",
    max_tokens=1024,
    messages=[{"role": "user", "content": "Classify: ..."}],
    output_format=Verdict,
)
verdict = resp.parsed_output   # validated Verdict instance
```

Raw-schema path: `output_config={"format": {"type": "json_schema", "schema": {...}}}` —
schema must set `additionalProperties: False` and `required`. Incompatible with citations.

## 4. Streaming and max_tokens [API-DOC, 2026-06-24]

- **Stream any request with `max_tokens > ~16000`.** The SDK refuses non-streaming requests it
  estimates will exceed ~10 minutes (raises `ValueError`); idle connections drop.
- Max output: 128K tokens (Haiku 4.5: 64K).
- Defaults [GENERAL]: `~16000` non-streaming, `~64000` streaming; go lower only with a hard
  reason (classification `~256`, cost cap).

```python
with client.messages.stream(
    model="claude-opus-4-8",
    max_tokens=64000,
    messages=[{"role": "user", "content": "..."}],
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
    final = stream.get_final_message()   # full Message incl. usage + stop_reason
```

## 5. stop_reason handling [API-DOC, 2026-06-24]

Always branch on `response.stop_reason` before reading `response.content`:

| `stop_reason` | Meaning | What to do |
|---|---|---|
| `end_turn` | Finished naturally | Read content; exit loops |
| `max_tokens` | Hit the output cap | Raise `max_tokens` / stream / retry |
| `stop_sequence` | Hit a custom stop sequence | Expected — handle per your protocol |
| `tool_use` | Model wants tool calls | Execute tools, send results, continue (see §6) |
| `pause_turn` | Server-tool loop paused | Re-send: history + assistant content, no extra user text; cap continuations |
| `refusal` | Safety decline (HTTP 200!) | Check `stop_details` (populated ONLY here — `null` otherwise); do not retry same prompt; content may be empty |
| `model_context_window_exceeded` | Context window exhausted (≠ `max_tokens`) | Compact/trim history, then retry |

```python
if response.stop_reason == "refusal":
    if response.stop_details:                      # guard — null for every other stop_reason
        log(response.stop_details.category)        # e.g. "cyber", "bio", or None
elif response.stop_reason == "model_context_window_exceeded":
    compact_history()
```

## 6. Tool-use loop pattern [API-DOC, 2026-06-24]

Three non-negotiable mechanics:
1. **Append the FULL `response.content`** (incl. `tool_use` and thinking blocks) as the assistant
   turn — never just the text.
2. **All `tool_result` blocks go in ONE user message**, each with the matching `tool_use_id`.
   Splitting across messages silently degrades parallel tool calling.
3. **Parse `tool_use.input` as an object** (the SDK gives you a parsed dict) — never string-match
   serialized JSON (escaping varies by model).

```python
messages = [{"role": "user", "content": user_input}]
while True:
    response = client.messages.create(
        model="claude-opus-4-8", max_tokens=16000, tools=tools, messages=messages,
    )
    if response.stop_reason == "pause_turn":
        messages.append({"role": "assistant", "content": response.content})
        continue
    if response.stop_reason != "tool_use":
        break
    messages.append({"role": "assistant", "content": response.content})   # rule 1
    tool_results = []
    for block in response.content:
        if block.type == "tool_use":
            try:
                result = execute_tool(block.name, block.input)             # rule 3: dict
                tool_results.append({"type": "tool_result",
                                     "tool_use_id": block.id, "content": result})
            except Exception as e:
                tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                     "content": f"Error: {e}", "is_error": True})
    messages.append({"role": "user", "content": tool_results})            # rule 2: one message
```

Alternative — SDK beta tool runner (`anthropic.beta_tool` decorator +
`client.beta.messages.tool_runner(...)`, both present on 0.116.0 [VERIFIED 2026-07-07]):
it drives the loop for you. Use the manual loop when you need approval gates, logging,
or cost tracking per iteration. Failed tools: return `tool_result` with `is_error: True` —
never drop the result.

## 7. Prompt caching [API-DOC, 2026-06-24]

**Caching is a prefix match.** One changed byte anywhere in the prefix invalidates everything
after it. Render order: `tools` → `system` → `messages`. Stable content first; volatile content
(timestamps, per-request IDs, the varying question) after the last breakpoint.

- Breakpoint: `cache_control={"type": "ephemeral"}` (5-min TTL; `"ttl": "1h"` available).
  Max **4** breakpoints per request.
- **Minimum cacheable prefix on Opus 4.8: 4096 tokens.** Shorter prefixes silently don't cache —
  no error, just `cache_creation_input_tokens: 0`.
- Economics: cache reads ≈ **0.1×** input price; writes ≈ **1.25×** (5m) / **2×** (1h).

```python
response = client.messages.create(
    model="claude-opus-4-8", max_tokens=16000,
    system=[{"type": "text", "text": STABLE_SYSTEM_PROMPT,
             "cache_control": {"type": "ephemeral"}}],   # caches tools + system together
    messages=[{"role": "user", "content": varying_question}],
)
# Verify: nonzero on repeat requests means the cache works
print(response.usage.cache_read_input_tokens,
      response.usage.cache_creation_input_tokens)
```

Silent invalidators to grep for when `cache_read_input_tokens` stays 0:

| Pattern | Why it kills the cache |
|---|---|
| `datetime.now()` / timestamps in the system prompt | Prefix changes every request |
| `uuid4()` / request IDs early in content | Every request unique |
| `json.dumps(d)` without `sort_keys=True` | Non-deterministic bytes |
| Per-user IDs interpolated into `system` | No cross-user sharing |
| Tool set varying between requests / model switch | Tools render at position 0; caches are model-scoped |

## 8. Typed error handling [API-DOC, 2026-06-24; class names VERIFIED 2026-07-07 on anthropic 0.116.0]

The SDK auto-retries connection errors, 408, 409, 429, and ≥500 with exponential backoff
(`max_retries=2` default; override via `anthropic.Anthropic(max_retries=...)` or per-request
`client.with_options(timeout=..., max_retries=...)`; default timeout 10 min). Catch
most-specific-first; `APIConnectionError` is a sibling of `APIStatusError`, not a subclass
[VERIFIED 2026-07-07]:

```python
import anthropic

try:
    response = client.messages.create(...)
except anthropic.BadRequestError as e:          # 400 — fix the request, don't retry
    raise
except anthropic.AuthenticationError:           # 401 — key problem
    raise
except anthropic.NotFoundError:                 # 404 — usually a bad model ID
    raise
except anthropic.RateLimitError as e:           # 429 — honor retry-after
    wait = int(e.response.headers.get("retry-after", "60"))
except anthropic.APIStatusError as e:           # any other non-2xx (incl. 500, 529)
    log(e.status_code, e.message)
except anthropic.APIConnectionError:            # network failure, no HTTP response
    log("network error")
```

Every response exposes `._request_id` — log it when reporting failures to Anthropic.
Client construction: `anthropic.Anthropic()` reads `ANTHROPIC_API_KEY` (or
`ANTHROPIC_AUTH_TOKEN`, or an `ant auth login` profile). Key handling policy lives in
`fableopus-build-and-env`.

## 9. Token counting [API-DOC, 2026-06-24]

Use `client.messages.count_tokens(...)` — **never tiktoken** (OpenAI's tokenizer undercounts
Claude by 15–20%+, worse on code). Counts are model-specific: pass the same model ID you will
use for inference; do not reuse counts across models.

```python
n = client.messages.count_tokens(
    model="claude-opus-4-8",
    messages=[{"role": "user", "content": text}],
).input_tokens
```

## 10. Batches API [API-DOC, 2026-06-24]

**50% of standard prices** for non-latency-sensitive work (evals, backfills). Flow:
create → poll until `processing_status == "ended"` → stream results. **Results are unordered —
always key by `custom_id`, never by position.**

```python
batch = client.messages.batches.create(requests=[
    {"custom_id": f"case-{i}",
     "params": {"model": "claude-opus-4-8", "max_tokens": 1024,
                "messages": [{"role": "user", "content": q}]}}
    for i, q in enumerate(questions)
])
while client.messages.batches.retrieve(batch.id).processing_status != "ended":
    time.sleep(30)
out = {}
for r in client.messages.batches.results(batch.id):
    if r.result.type == "succeeded":
        out[r.custom_id] = r.result.message      # keyed by custom_id
    elif r.result.type == "errored":
        handle(r.custom_id, r.result.error)      # also: "canceled", "expired"
```

## 11. Usage accounting and cost math [API-DOC prices, 2026-06-24; arithmetic VERIFIED 2026-07-07]

Total prompt tokens = `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`.
`usage.input_tokens` is the **uncached remainder only** — a tiny value after a long cached run
is normal; check the sum.

Per-token rates derived from the §1 table for `claude-opus-4-8`:
uncached input $5.00/M · cache write (5m) $6.25/M (1.25×) · cache read $0.50/M (0.1×) · output $25.00/M.

Worked example — one agent-loop turn with `usage = {input_tokens: 2_000,
cache_creation_input_tokens: 8_000, cache_read_input_tokens: 30_000, output_tokens: 1_500}`
(total prompt = 40,000 tokens):

| Component | Tokens | Rate $/M | Cost |
|---|---:|---:|---:|
| Uncached input | 2,000 | 5.00 | $0.0100 |
| Cache write (5m) | 8,000 | 6.25 | $0.0500 |
| Cache read | 30,000 | 0.50 | $0.0150 |
| Output | 1,500 | 25.00 | $0.0375 |
| **Total** | | | **$0.1125** |

Same request fully uncached: 40,000 × $5.00/M + 1,500 × $25.00/M = **$0.2375** — caching cut
this turn's cost by ~53%. (Arithmetic recomputed in Python in this container, 2026-07-07.)
Cost-tracking conventions in operation: see `fableopus-run-and-operate`; measurement scripts:
`fableopus-diagnostics-and-tooling`.

## 12. Agent-loop and context-management guidance [API-DOC + GENERAL, labeled]

- [API-DOC] Long conversations: `pause_turn` resumes server tools (§5); server-side compaction
  exists as beta (`compact-2026-01-12`) — if used, append full `response.content` back so
  compaction blocks are preserved. Treat as "candidate — verify before relying on" (beta surface).
- [API-DOC] Keep the system prompt frozen and the tool list deterministic (sorted) — both for
  cache hits (§7) and reproducibility.
- [GENERAL] Charter defaults for this repo (2026-07-07, not incident-derived): cap agent-loop
  iterations explicitly; record `usage` per iteration; prefer the manual loop over the beta
  tool runner in production paths until the runner is validated here (see
  `fableopus-validation-and-qa` for what counts as validated).

## When NOT to use this skill

| You need... | Go to |
|---|---|
| Environment/bootstrap, uv, dependency policy, API-key handling | `fableopus-build-and-env` |
| How to run the app, logging/cost-tracking conventions | `fableopus-run-and-operate` |
| Symptom→triage for agent failures (rate limits, loops, cache misses) | `fableopus-debugging-playbook` |
| Runnable token/cost/latency measurement scripts | `fableopus-diagnostics-and-tooling` |
| System layering and design decisions (where the client wrapper lives) | `fableopus-architecture-contract` |
| Config/settings conventions (pydantic-settings) | `fableopus-config-and-flags` |
| Test/eval methodology and statistics | `fableopus-validation-and-qa`, `fableopus-evidence-and-methodology` |
| Changing any rule in this file | `fableopus-change-control` |

## Provenance and maintenance

- **[API-DOC]** facts: official Claude API documentation pack, cache date **2026-06-24**. On any
  drift symptom (unexpected 400, price mismatch, unknown stop_reason), re-verify at
  https://platform.claude.com/docs — Models Overview, Pricing, Adaptive Thinking, Prompt Caching,
  Batch Processing, Errors pages.
- **[VERIFIED 2026-07-07]**: SDK symbol presence (`messages.parse`, `messages.count_tokens`,
  `messages.stream`, `messages.batches.*`, `beta.messages.tool_runner`, `beta_tool`, all typed
  exception classes, exception hierarchy) checked by import against `anthropic` 0.116.0 in this
  container; §11 arithmetic recomputed in Python. No live API calls were made (no key in repo).
- Amending this file follows `fableopus-change-control` §4 like any skill under
  `.claude/skills/**`: dated price/version refreshes qualify for the fast path; anything
  else (new facts, scope or trigger changes) is the full `CC-CHARTER` path.

One-line re-verification commands (run inside the project after `fableopus-build-and-env` bootstrap):

```bash
uv run python -c "import anthropic; print(anthropic.__version__)"                     # SDK version
uv run python -c "import anthropic; c=anthropic.Anthropic(api_key='x'); print(all(hasattr(c.messages,a) for a in ('parse','count_tokens','stream')))"  # SDK surface
uv run python -c "import anthropic; print(issubclass(anthropic.RateLimitError, anthropic.APIStatusError))"  # exception hierarchy
python3 -c "print((2000*5 + 8000*6.25 + 30000*0.5 + 1500*25)/1e6)"                    # §11 example -> 0.1125
curl -s https://platform.claude.com/docs/en/about-claude/models/overview.md | head -50  # live model/pricing drift check
```
