---
name: fableopus-architecture-contract
description: >
  The INTENDED architecture for the fableopus Python Claude-agent app (nothing is built yet).
  Load BEFORE creating any new module, deciding where retries/streaming/caching/usage-capture
  logic lives, adding a second code path to the Anthropic API, changing the transcript format,
  or when a proposed change might break a stated invariant (e.g. "can I call anthropic.Anthropic()
  here?", "where do I read an env var?"). Do NOT load for Claude API parameter details
  (see claude-agents-reference), environment/uv setup (see fableopus-build-and-env), the
  add-a-setting checklist (see fableopus-config-and-flags), or merge/review gates
  (see fableopus-change-control).
---

# fableopus Architecture Contract

**STATUS: PRE-IMPLEMENTATION CHARTER (2026-07-07). Zero application code exists.**
The working tree contains only `.claude/` (this skill library), `.git/`, and transient tool caches — no `src/`, no `pyproject.toml` [VERIFIED 2026-07-08: `ls -A .`]. Every decision below is an *initial charter decision*, not incident-derived. Nothing here has survived contact with real code — treat each decision as the default you follow **and** as a hypothesis you may overturn via the ADR protocol (§5).

Read this before writing the first module. When code and this contract disagree, one of them is wrong — file an ADR, do not silently drift.

## 1. Layer map (intended)

Data flows top → bottom; imports point bottom → top only (a layer may import layers above it in this table, never below).

```
settings  →  client wrapper  →  agent loop  →  tool registry
                                     ↓
                       transcript & artifact persistence
                                     ↓
                                eval harness
```

| # | Layer | Proposed home (charter — rename via ADR) | Owns | Must NOT do |
|---|-------|------------------------------------------|------|-------------|
| 1 | Settings | `src/fableopus/settings.py` | ALL config: one pydantic-settings `BaseSettings` class, `FABLEOPUS_` env prefix, `.env` support, `SecretStr` for the API key | Business logic; network calls |
| 2 | API client wrapper | `src/fableopus/client.py` | The ONLY module that imports `anthropic`. Retries, timeouts, streaming, cache breakpoints, usage capture, request-ID logging | Agent/tool semantics; deciding *what* to say to the model |
| 3 | Agent loop | `src/fableopus/loop.py` | Turn-taking: send → inspect `stop_reason` → dispatch tools → append results → repeat; termination and step budget | Direct `anthropic` imports; parsing raw SSE; env reads |
| 4 | Tool registry | `src/fableopus/tools/` | Tool JSON schemas + handlers co-located per tool; a single registry mapping name → (schema, handler) | Calling the API; global mutable state |
| 5 | Transcript & artifact persistence | `src/fableopus/transcripts.py` | Append-only JSONL per run under `runs/<run_id>/`: every request/response, usage block, request ID, tool I/O | Interpreting results; deleting/rewriting past events |
| 6 | Eval harness | `evals/` | Replaying tasks against the loop, scoring, reading transcripts for cost/latency | A second client path; its own config mechanism |

The layer *responsibilities* above are the contract; the file paths are charter proposals [GENERAL]. Logging/run conventions live in `fableopus-run-and-operate`; test conventions in `fableopus-validation-and-qa`.

## 2. Load-bearing decisions (WHY + revisit-when)

Each decision is a charter rule (2026-07-07), not incident-derived. Status legend: **charter** = decided pre-code; nothing is **proven** yet.

### D1 — Config exclusively via pydantic-settings

- **Decision.** One `BaseSettings` subclass, `env_prefix="FABLEOPUS_"`, `.env` file support, `SecretStr` for `ANTHROPIC` key material. No `os.environ`/`os.getenv` anywhere else.
- **Why.** Typed, validated, single place to audit what is configurable; secrets masked in reprs. Pattern executed successfully in this container [VERIFIED 2026-07-07: `SecretStr` masked the key, env prefix and int coercion worked with pydantic-settings 2.14.x under `uv run`].
- **Revisit when...** per-run overrides (e.g. eval sweeps varying model/effort) make a global settings object awkward — the likely fix is an explicit `RunConfig` dataclass layered on top, via ADR.
- Catalog of actual settings and the add-a-setting checklist: single home is `fableopus-config-and-flags`.

### D2 — One thin client wrapper owns the entire Anthropic API surface

- **Decision.** `client.py` is the sole importer of `anthropic`. It owns: retry policy (SDK default `max_retries=2`, default read timeout 600 s [VERIFIED 2026-07-07 against anthropic SDK 0.116.0]), the streaming decision, prompt-cache breakpoint placement, and capturing `response.usage` + `response._request_id` for every call.
- **Why.** Retries, caching, and usage accounting are cross-cutting; scattering them produces double-retry bugs, silent cache invalidation, and unaccounted spend [GENERAL]. Streaming is required in practice for `max_tokens > ~16000` (SDK timeout guard) [API-DOC 2026-06-24] — one enforcement point beats N call sites.
- **Revisit when...** a use case genuinely needs a different transport (Batches API at 50% price [API-DOC], token counting) — extend the wrapper, do not bypass it; if the wrapper grows past ~300 lines of policy, split it via ADR.

### D3 — Agent loop is an explicit hand-written loop, not a framework

- **Decision.** Manual tool-use loop per the documented pattern: append the full `response.content` as the assistant turn, then one user message containing ALL `tool_result` blocks with matching `tool_use_id`s [API-DOC 2026-06-24]. No LangChain-style framework; the SDK's beta `tool_runner` is a *candidate*, not the charter default.
- **Why.** The project's stated goal is product reliability; an explicit loop is inspectable, transcript-friendly, and has no hidden retry/parsing behavior [GENERAL]. `tool_runner` is beta-namespaced — adopting a beta surface as the core loop is a stability risk taken only deliberately.
- **Revisit when...** the manual loop accretes >1 screen of bookkeeping that `client.beta.messages.tool_runner(...)` demonstrably handles — run both in the eval harness, then ADR.

### D4 — Tools: schema and handler co-located, registered centrally

- **Decision.** Each tool is one module containing its JSON schema and its handler; a registry dict is the loop's only lookup. Handlers receive `tool_use.input` as a parsed object — never string-match serialized JSON [API-DOC 2026-06-24].
- **Why.** Schema/handler drift is the classic tool-use failure; co-location makes drift visible in one diff [GENERAL].
- **Revisit when...** tool count exceeds ~10 or tools need per-run enablement — likely move to entry-point-style registration, via ADR.

### D5 — Every run persists a transcript with usage data, append-only JSONL

- **Decision.** No run — interactive, scripted, or eval — completes without writing `runs/<run_id>/transcript.jsonl`: **one line per API round-trip**, capturing request params (minus secrets), full raw response content, `usage` (all four token fields), `stop_reason`, `_request_id`, and wall-clock timing. This contract pins WHAT is captured; the exact line schema (field names and shapes) is single-homed in `fableopus-run-and-operate` §2, which carries exactly this field set — amend both files in the same change set if either moves.
- **Why.** Transcripts are the raw material for debugging, cost accounting, and evals; retrofitting capture after incidents means the incident you need data for has none [GENERAL]. Total prompt cost is only computable as `input_tokens + cache_creation_input_tokens + cache_read_input_tokens` [API-DOC 2026-06-24], so all fields must be stored.
- **Revisit when...** transcript volume or PII handling forces rotation/redaction policy — ADR, coordinated with `fableopus-run-and-operate`.

### D6 — Eval harness consumes production transcripts, not a parallel pipeline

- **Decision.** The harness drives the real agent loop and scores from the same JSONL transcripts (D5). No mock-only path to the model.
- **Why.** A separate eval pipeline measures the pipeline, not the product [GENERAL]. Statistics discipline for nondeterministic evals: single home is `fableopus-evidence-and-methodology`.
- **Revisit when...** eval cost demands cached/replayed responses — add a replay mode inside the wrapper (D2), via ADR.

### D7 — Default model `claude-opus-4-8`; model choice is a setting, not a literal

- **Decision.** Model ID lives only in settings defaults. Default `claude-opus-4-8` (1M context, $5/$25 per MTok) [API-DOC 2026-06-24]. Exact IDs, no date suffixes.
- **Why.** Hard-coded model strings are the top source of accidental-cost and migration pain [GENERAL]. Model selection guidance: single home is `claude-agents-reference`.
- **Revisit when...** eval data shows a cheaper model (`claude-sonnet-5`, `claude-haiku-4-5`) meets thresholds — ADR with the eval numbers attached.

### D8 — uv-managed project, src/ layout

- **Decision.** Bootstrap and dependency policy exactly as prescribed in `fableopus-build-and-env` (its single home). This contract only pins the consequence: layer homes live under `src/fableopus/`.
- **Revisit when...** never independently — any change goes through `fableopus-build-and-env` + `fableopus-change-control`.

## 3. Invariants (must hold once code exists)

No code exists yet, so every check below is a **candidate check** — commands are syntactically ready but have never run against real project code. Wire them into CI when the referenced paths exist (gate ownership: `fableopus-change-control`).

| ID | Invariant | Candidate check (run from repo root) |
|----|-----------|--------------------------------------|
| INV-1 | Only `client.py` imports `anthropic` | `grep -rn "import anthropic\|from anthropic" src/ \| grep -v "client.py"` → must print nothing |
| INV-2 | No env reads outside settings | `grep -rn "os.environ\|os.getenv" src/ \| grep -v "settings.py"` → must print nothing |
| INV-3 | No model IDs outside settings defaults | `grep -rn "claude-" src/ \| grep -v "settings.py"` → must print nothing |
| INV-4 | Every run writes a transcript with all four usage token fields | pytest asserting `cache_read_input_tokens` et al. present in each transcript line (home: `fableopus-validation-and-qa`) |
| INV-5 | Transcripts are append-only | no code path opens `transcript.jsonl` in `"w"` mode after creation; `grep -rn '"w"' src/fableopus/transcripts.py` reviewed manually |
| INV-6 | Streaming for large outputs — **single home for the wrapper's behavior**: the wrapper **auto-switches** to `client.messages.stream(...)` whenever `max_tokens > 16000` (the SDK's practical non-streaming guard [API-DOC]), even when `settings.streaming` is False; it logs the override and never rejects the request (charter 2026-07-07; `fableopus-config-and-flags` §3 cross-references this row) | unit test both branches: ≤16000 honors `settings.streaming`; >16000 streams regardless |
| INV-7 | Token counting only via `client.messages.count_tokens(...)`, never tiktoken (undercounts Claude 15–20%+) [API-DOC] | `grep -rn "tiktoken" src/ pyproject.toml` → must print nothing |
| INV-8 | Errors handled as typed SDK exceptions, most-specific-first; every failure log includes `_request_id` [API-DOC] | code review + a wrapper test forcing `anthropic.RateLimitError` |

Breaking an invariant is a **behavior-class change** — see `fableopus-change-control` before merging, and file an ADR (§5).

## 4. Known-weak points (all unproven — riskiest first)

State these plainly; do not let future docs launder them into "established design".

1. **The wrapper-owns-everything bet (D2).** Riskiest assumption: retries + streaming + cache breakpoints + usage capture can share one module without the abstraction leaking into the loop. Streaming in particular may force the loop to see partial events. No evidence either way yet.
2. **Transcript schema designed before any real run (D5).** The JSONL field set is a guess; the eval harness (built last) may need fields we didn't capture. Mitigation: store full raw response content, not a projection — the `content` field of the `fableopus-run-and-operate` §2 schema.
3. **Global settings vs per-run config (D1).** Eval sweeps almost certainly need per-run overrides; the charter has no answer beyond "add RunConfig later", which is hand-waving until designed.
4. **Manual loop maintenance cost (D3).** `pause_turn` resumption, `model_context_window_exceeded`, and `refusal` stop reasons [API-DOC] each add loop branches; the "explicit is better" bet may not survive all of them.
5. **Cache economics unmeasured.** Charter assumes prompt caching pays off (reads ≈0.1×, writes ≈1.25× for 5 m TTL, min cacheable prefix 4096 tokens on Opus 4.8 [API-DOC]) — but breakpoint placement is workload-dependent and we have zero workloads. Verify via `response.usage.cache_read_input_tokens` once real traffic exists.
6. **Import-direction rule is untested tooling-wise.** No import-linter config exists; INV-1/INV-2 greps are approximations, not proofs.

## 5. ADR protocol

ADR = Architecture Decision Record: a short document capturing one decision, its context, and its consequences, so future readers know *why* — not just *what*.

**An ADR is required when a change would:**

- [ ] Add, remove, merge, or re-home a layer from the §1 table
- [ ] Move ownership of retries, streaming, caching, or usage capture out of the client wrapper
- [ ] Change the transcript schema or its append-only guarantee
- [ ] Change the default model or add a bypass around the wrapper (incl. adopting `tool_runner`)
- [ ] Weaken or delete any invariant in §3
- [ ] Overturn any D1–D8 decision or trip a "revisit when..." condition

**Procedure:**

1. Write the ADR using the template — single home: `fableopus-docs-and-writing`.
2. File the record in `docs/decisions/` using the numbering and status conventions — single home: `fableopus-decision-log`.
3. Route the change through the gates for its class — single home: `fableopus-change-control`.
4. Update the affected section of THIS skill in the same change set (a stale contract is worse than none).

Small choices (variable names, private helpers, test structure) never need an ADR — the trigger list above is exhaustive on purpose.

## When NOT to use this skill

| If you need... | Go to |
|----------------|-------|
| Claude API params, model IDs/pricing, caching mechanics, agent-loop code patterns | `claude-agents-reference` |
| Creating the project, uv bootstrap, dependencies, API-key handling | `fableopus-build-and-env` |
| Adding/reading a config value, the settings catalog | `fableopus-config-and-flags` |
| Running the app, logging/run-directory conventions | `fableopus-run-and-operate` |
| Merge gates, change classification, amending skills | `fableopus-change-control` |
| ADR/README templates and house style | `fableopus-docs-and-writing` |
| Where decision records live + the archaeology protocol | `fableopus-decision-log` |
| Test/eval evidence standards | `fableopus-validation-and-qa`, `fableopus-evidence-and-methodology` |
| Debugging a live failure (rate limits, tool loops, cache misses) | `fableopus-debugging-playbook` |

## Provenance and maintenance

- Charter authored 2026-07-07 against a repository with no application code (zero commits at discovery; working tree held only the in-authoring `.claude/` skill tree and `.git/`). Re-checked 2026-07-08: still no `src/`, no `pyproject.toml`; the only commit is the skill-library checkpoint `dc7a6ce` [VERIFIED 2026-07-08: `ls -A .` and `git log --oneline --all`]. No project history exists; nothing in this file is incident-derived.
- pydantic-settings pattern (D1) executed in this container on 2026-07-07: `BaseSettings` with `env_prefix="FABLEOPUS_"`, `.env` support, `SecretStr` masking, and int coercion from env all worked under `uv run --with pydantic-settings` [VERIFIED 2026-07-07].
- anthropic SDK defaults (D2) checked on 2026-07-07: version 0.116.0, client default `max_retries=2`, default read timeout 600 s [VERIFIED 2026-07-07].
- All `[API-DOC]` claims come from the official Claude API docs pack, cache date 2026-06-24 — re-check them there if models/pricing/params may have moved.
- Candidate checks in §3 have never run against real code (none exists). Promote them to CI when `src/` appears.

Re-verification one-liners:

```bash
ls src 2>&1                                   # still "No such file"? contract is still pre-implementation
python3 --version && uv --version                                    # expect 3.11.15 / 0.8.17 (container drift check)
uv run python -c "import anthropic; print(anthropic.__version__)"    # inside the project once it exists; charter baseline 0.116.0
uv run python -c "import anthropic; print(anthropic.Anthropic(api_key='x').max_retries)"  # expect 2 (D2 baseline)
uv run python -c "import pydantic_settings; print(pydantic_settings.version.VERSION)"     # charter baseline 2.14.x
```
