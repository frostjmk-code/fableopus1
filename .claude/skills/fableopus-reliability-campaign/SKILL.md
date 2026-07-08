---
name: fableopus-reliability-campaign
description: >-
  The phase-gated campaign plan for this repo's hardest live problem: taking the empty
  fableopus repo to a MEASURABLY reliable Claude agent. Load when deciding what to build
  next, asking "what phase is the campaign in?", wiring the first live API call, standing
  up the eval harness and golden tasks, adding fault-injection/retry tests, setting cost or
  latency budgets in CI, or deciding whether to adopt structured outputs / prompt caching /
  model routing / retry tuning. Do NOT load for Claude API parameter facts
  (claude-agents-reference), environment bootstrap mechanics (fableopus-build-and-env),
  live failure triage (fableopus-debugging-playbook), eval statistics math
  (fableopus-evidence-and-methodology), or merge gates themselves (fableopus-change-control).
---

# fableopus reliability campaign: zero → measurably reliable agent

**STATUS: PRE-DECLARED CAMPAIGN PLAN (2026-07-07), NOT A RECORD.** The repo was empty at
charter time (zero commits) [VERIFIED 2026-07-07]. Phase 0's mechanics were executed
end-to-end in this container class; **phases 1–4 are UNBUILT** — their build steps are
candidates, declared now so the gates cannot be moved after the fact. Gate-check commands
marked [VERIFIED 2026-07-07] were executed against fixtures (exact runs in Provenance).
No phase has been completed. Do not cite this file as evidence that any phase passed.

**Campaign definition of done.** The agent is "measurably reliable" when: every golden
task has a pre-declared threshold row in the `fableopus-validation-and-qa` §5 registry,
each threshold is met at its declared sample size with a confidence interval computed per
`fableopus-evidence-and-methodology`, and cost/latency budget checks are green in CI.
Success is a set of numbers meeting pre-declared bars. **It is never judged by eye**
(charter rule 2026-07-07; rationale: E0 eyeballing is inadmissible evidence per
`fableopus-validation-and-qa` §1).

Campaign rules (charter, 2026-07-07 — not incident-derived):

1. Phases complete in order. Do not start phase N+1 while phase N's gate is red.
2. A gate is a command with an expected observation. "Looks done" does not open a gate.
3. Every gate result — pass or fail — is pasted output, never asserted prose
   (`fableopus-change-control` rule N8).
4. Phase completion and every solution-menu adoption route through the Promotion
   protocol (§P) — no self-certification.

## Phase map

| Phase | Deliverable | Gate (one line) | Status 2026-07-07 |
|---|---|---|---|
| 0 | Bootstrapped env | `uv run pytest -q` green; `import anthropic` prints 0.116.0 | mechanics verified, repo not yet bootstrapped |
| 1 | Walking skeleton: one wrapped live call → persisted transcript | transcript exists, `usage.input_tokens > 0`, cost computable | unbuilt |
| 2 | Eval harness + first golden tasks | pass rate over n≥20 runs/task with CI, threshold pre-declared | unbuilt |
| 3 | Failure-mode hardening | injected 429/timeout tests pass deterministically, offline, keyless | unbuilt (test pattern verified) |
| 4 | Budgets + regression gates in CI | a deliberate regression turns the check red | unbuilt (check commands verified) |

## Phase 0 — bootstrap the environment

**Build step.** Run the prescribed bootstrap sequence from `fableopus-build-and-env` §2
(its single home — do not copy it here): `uv init --package`, `uv add anthropic
pydantic-settings`, `uv add --dev pytest ruff`, smoke test, `.gitignore` fix for `.env`.

**Gate** [VERIFIED 2026-07-07 — full sequence executed in a scratch project in this
container class]:

```bash
uv run pytest -q                                                    # expect: 1 passed, exit 0
uv run python -c "import anthropic; print(anthropic.__version__)"   # expect: 0.116.0
uv run ruff check .                                                 # expect: All checks passed!
```

**Branch rules:**

| If you see instead | Do |
|---|---|
| `ModuleNotFoundError: anthropic` or wrong version | You ran bare `python`/`pytest` — trap T1 in `fableopus-build-and-env`; always `uv run` |
| pytest exit code 5 (`no tests ran`) | Zero tests collected is a failure — add the smoke test per `fableopus-build-and-env` §2 step 4 (trap T4) |
| TLS / 403 / 407 during `uv add` | Proxy trap T3 in `fableopus-build-and-env`; never disable TLS |
| Key questions ("where does ANTHROPIC_API_KEY go?") | `fableopus-build-and-env` §4 key discipline; complete its checklist BEFORE creating `.env` |

## Phase 1 — walking skeleton: one wrapped call, one persisted transcript

**Build step (candidate — nothing exists yet).** Implement the minimum of layers 1, 2 and
5 from `fableopus-architecture-contract`: `settings.py` (config), `client.py` (the ONLY
`anthropic` importer; captures `response.usage` + `response._request_id`), and
`transcripts.py` (append-only `runs/<id>/transcript.jsonl` per the `fableopus-run-and-operate`
§2 schema). Then make ONE live call with a real key (default model `claude-opus-4-8`
[API-DOC, cache 2026-06-24]). Invocation shape per `fableopus-run-and-operate` §1, e.g.
`uv run fableopus run "say hello" --run-slug walking-skeleton` — candidate until the CLI
exists.

**Gate** — the checks below were executed against a schema-conformant fixture transcript
[VERIFIED 2026-07-07]; run them against your real run directory:

```bash
RUN=$(ls -1d runs/*/ | sort | tail -1)                 # latest run
test -s "$RUN/transcript.jsonl" && echo "transcript exists"
jq -es '[.[] | select(.role=="assistant")] | length > 0 and all(.usage.input_tokens > 0)' \
    "$RUN/transcript.jsonl"                             # expect: true, exit 0
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/transcript_stats.py \
    "$RUN/transcript.jsonl"                             # expect: nonzero cost line, exit 0
```

Expected observations at the gate: `jq` prints `true` (exit 0); `transcript_stats.py`
prints token sums with `input_tokens > 0` and an `estimated_cost_usd` line (fixture run
produced `cost[claude-opus-4-8]: $0.032000`, exit 0) [VERIFIED 2026-07-07]. A one-call
Opus 4.8 run costs cents, not dollars — a $0.000000 or multi-dollar result means the
transcript writer or the model choice is wrong.

**Branch rules:**

| If you see instead | Do |
|---|---|
| HTTP 400 `invalid_request_error` | `fableopus-debugging-playbook` §400 rows (removed sampling params, `budget_tokens`, prefill are the top causes) |
| `TypeError: Could not resolve authentication method` or 401 | No key resolved — `fableopus-build-and-env` §4; the constructor not raising proves nothing |
| `jq` prints `false` (exit 1) | Transcript writer is broken — fix against the `fableopus-run-and-operate` §2 line schema; the fixture with `input_tokens: 0` reproduced exactly this [VERIFIED 2026-07-07] |
| `transcript_stats.py` exit 1 (malformed lines) | Same: fix the writer before trusting any totals (`fableopus-diagnostics-and-tooling` §5) |
| Tempted to eyeball the reply text as the gate | Fenced path W1 (§F). The gate is the artifact, not the prose |

## Phase 2 — eval harness and first golden tasks

**Build step (candidate).** Build the eval harness as layer 6 of
`fableopus-architecture-contract` (drives the real loop, scores from the same
transcripts — no parallel pipeline). Define 3–5 **golden tasks**: fixed input + a
machine-checkable success predicate (assert properties, never exact-string equality
against model prose). For each task, BEFORE any scored run: declare a threshold row
(metric, value, N, exact model ID + params, date) in the `fableopus-validation-and-qa`
§5 registry, with N chosen from the sample-size guidance in
`fableopus-evidence-and-methodology` — **n ≥ 20 runs per task is the campaign floor**
(charter rule 2026-07-07; the statistics live in that skill, not here).

**Gate.** A measured pass rate per task, over the declared N, with a confidence interval,
recorded before anyone claims a reliability number. Counting-loop mechanics
[VERIFIED 2026-07-07 with a deterministic stand-in command — NOT a real eval; it produced
`16/20` by construction]:

```bash
pass=0; n=20
for i in $(seq 1 $n); do
  if uv run fableopus eval golden/task-01 >/dev/null; then pass=$((pass+1)); fi   # candidate CLI
done
echo "task-01: $pass/$n"        # expect: a fraction, e.g. 16/20 -> p_hat=0.80; attach CI per fableopus-evidence-and-methodology
```

Expected observations at the gate: each golden task has (a) a registry row dated BEFORE
its runs, (b) a pass count over n≥20, (c) a CI, (d) verdict vs threshold. **No single
number without its N and CI is admissible** (E3 discipline, `fableopus-validation-and-qa` §1).

**Branch rules:**

| If you see instead | Do |
|---|---|
| Variance huge / CI too wide to decide | `fableopus-evidence-and-methodology` sample-size table — increase N; never narrow the CI by cherry-picking runs |
| Task passes sometimes, fails sometimes | `fableopus-debugging-playbook` §flaky — separate model variance from harness bugs before touching N |
| Urge to adjust the threshold after seeing results | Fenced path W5 (§F). Declare a NEW experiment via `fableopus-change-control` instead |
| Eval cost is painful | Batches API is 50% price for non-latency work [API-DOC]; adoption is a menu item (§M) with obligations |

## Phase 3 — failure-mode hardening

**Build step (candidate).** In `client.py` (single owner per `fableopus-architecture-contract`
D2): catch typed exceptions most-specific-first, log `_request_id` on every failure, never
retry 400/404 [API-DOC]. Then add **fault-injection tests** — deterministic, offline,
keyless — using `httpx.MockTransport` (mocking pattern home: `fableopus-validation-and-qa` §3).
This exact test triple was written and executed on 2026-07-07 (anthropic 0.116.0,
httpx 0.28.1, pytest 9.1.1, no API key in the environment): **3 passed in 1.40s**
[VERIFIED 2026-07-07]:

```python
# tests/test_fault_injection.py — condensed; injected 429 uses headers={"retry-after": "0"}
# so the SDK's honored backoff is zero seconds and the test stays fast [VERIFIED 2026-07-07].
def test_injected_429_then_200_recovers_via_sdk_retry():   # handler: 429 once, then 200
    resp = _create(make_client(handler, max_retries=2))
    assert resp.content[0].text == "recovered" and calls["n"] == 2   # exactly one retry

def test_injected_429_exhausts_retries_and_raises_typed_error():   # handler: always 429
    with pytest.raises(anthropic.RateLimitError):
        _create(make_client(handler, max_retries=1))
    assert calls["n"] == 2                                  # initial attempt + 1 retry

def test_injected_timeout_raises_typed_timeout_error():     # handler raises httpx.ReadTimeout
    with pytest.raises(anthropic.APITimeoutError):
        _create(make_client(handler, max_retries=0))
```

**Gate:**

```bash
env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN uv run pytest -q tests/test_fault_injection.py
# expect: 3 passed in ~1.4s, exit 0                          [VERIFIED 2026-07-07 in scratch project]
for i in $(seq 1 10); do
  env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN uv run pytest -q tests/test_fault_injection.py \
    >/dev/null || echo "FLAKY at run $i"
done                                                         # expect: no FLAKY lines — fully deterministic
```

**Branch rules:**

| If you see instead | Do |
|---|---|
| `RateLimitError` never raised | `max_retries` not reaching the client — wrapper wiring bug; the SDK auto-retries 408/429/5xx (default `max_retries=2`) so the mock must out-fail the retries [API-DOC] |
| Test hangs for seconds/minutes | Injected 429 lacks `retry-after: 0` — SDK is sleeping its backoff; add the header [VERIFIED 2026-07-07] |
| Passes with key set, fails keyless (or vice versa) | Mock transport not wired; a real network path leaked in — the whole suite must be E1/E2 offline (`fableopus-validation-and-qa` §2) |
| Real (non-injected) 429/529 during live runs | `fableopus-debugging-playbook` §429 — that is triage, not this phase's scope |

## Phase 4 — budgets and regression gates in CI

**Build step (candidate).** From Phase 2's measured baselines, declare per-golden-task
budgets: `estimated_cost_usd` and `wall_time_s` ceilings (baseline + agreed headroom;
declaring them is a `CC-BEHAVIOR` change via `fableopus-change-control`). Enforce in CI
against each eval run's `summary.json` (`fableopus-run-and-operate` §2 schema):

```bash
jq -e '.estimated_cost_usd <= 0.50 and .wall_time_s <= 60' "$RUN/summary.json"
# within budget -> exit 0; breach -> exit 1                  [VERIFIED 2026-07-07 against fixtures, both branches]
```

(0.50/60 are placeholders — real budgets come from measured baselines, never from this file.)

**Gate — prove the gate can fail.** A regression gate that has never been red is
unproven. Temporarily set a budget below the measured baseline, run the check, observe
exit 1 / red CI, then restore the real budget in the same change. Expected observation:
the fixture breach case returned exit 1 [VERIFIED 2026-07-07]; your CI must show the
same red before this phase closes.

**Branch rules:**

| If you see instead | Do |
|---|---|
| Cost breach on a real run | Measure before fixing: `transcript_stats.py` reading order in `fableopus-diagnostics-and-tooling` §5 (cache misses vs output verbosity vs context bloat) |
| Latency budget questioned | `wall_time_s` is a run span, NOT per-request latency; a per-request latency script over `events.jsonl` is planned-not-shipped (`fableopus-diagnostics-and-tooling` §3) — do not claim latency numbers from spans |
| Urge to raise the budget to go green | That is a `CC-BEHAVIOR` threshold change — `fableopus-change-control` gate, never in the same PR as the regressing change |

## §M — Solution menu (ranked; each adoption carries obligations)

Ranked by expected reliability-per-effort for THIS project [GENERAL judgment, 2026-07-07 —
no project data exists yet]. Adopting ANY item = Promotion protocol §P.

| Rank | Lever | Justified when | MUST measure before adoption | Obligations on adoption |
|---|---|---|---|---|
| 1 | **Structured outputs over prose parsing** — `output_config={"format": ...}` or `client.messages.parse(..., output_format=Model)` → `response.parsed_output` [API-DOC]; `messages.parse` exists on SDK 0.116.0 [VERIFIED 2026-07-07] | Any model output that code parses; also the mandated replacement for assistant prefill (400 on 4.6+) [API-DOC] | Parse-failure rate of the current approach on golden tasks over n≥20 vs the structured path (E3, before/after) | Golden tasks re-scored; schema changes become `CC-BEHAVIOR` |
| 2 | **Prompt caching** — `cache_control={"type": "ephemeral"}` breakpoints [API-DOC] | A stable prefix ≥4096 tokens (Opus 4.8 minimum) reused across requests [API-DOC] | `cache_read_input_tokens > 0` on request 2 via `transcript_stats.py`, and cost delta on the same golden set | Audit prefix for silent invalidators (timestamps/UUIDs/unsorted `json.dumps`) per `fableopus-debugging-playbook` §cache; hit ratio tracked per run |
| 3 | **Model routing** Opus 4.8 / Sonnet 5 / Haiku 4.5 (IDs + prices: `claude-agents-reference`) | Phase 4 budget pressure, or a cheaper model plausibly meets thresholds | Per-model pass rate over the declared N with CIs on the SAME golden tasks; decision rule per `fableopus-evidence-and-methodology` — not "looked similar" | ADR per `fableopus-architecture-contract` D7 with the eval numbers attached; routing config via `fableopus-config-and-flags` |
| 4 | **Retry tuning** — `client.with_options(max_retries=..., timeout=...)` [API-DOC] | Transcripts show a measured rate of `RateLimitError`/timeouts the default `max_retries=2` does not absorb | Failure rate before, over enough runs to be a rate not an anecdote; Phase 3 suite re-run green after | Never retry 400/404 [API-DOC]; retry policy stays in the wrapper only (`fableopus-architecture-contract` D2/INV-8) |

## §F — Fenced-off wrong paths

These are pre-committed prohibitions (charter, 2026-07-07), fenced BEFORE anyone burns
time on them. Violating one voids the evidence produced with it.

| # | Wrong path | Why fenced | Do instead |
|---|---|---|---|
| W1 | Judging outputs by eye | E0 = inadmissible; "looked fine" measures the reader's mood [GENERAL] | Machine-checkable predicates + thresholds (`fableopus-validation-and-qa` §1/§5) |
| W2 | Single-run conclusions ("ran it once, it works / it's broken") | Nondeterministic system; one run is a coin observed once [GENERAL] | Rates over declared N with CI (`fableopus-evidence-and-methodology`); triage flakiness via `fableopus-debugging-playbook` §flaky |
| W3 | tiktoken (or any local tokenizer) for token counts | Undercounts Claude tokens 15–20%+ [API-DOC]; poisons every budget built on it | `client.messages.count_tokens(...)` only; `fableopus-architecture-contract` INV-7 greps for offenders |
| W4 | String-matching serialized tool-call JSON | Serialization order/whitespace is not contractual [API-DOC] | Parse `tool_use.input` as an object; assert on fields |
| W5 | Changing thresholds or budgets mid-experiment | Curve-fitting the bar to the outcome — the result stops being evidence (`fableopus-validation-and-qa` §5) | Finish the experiment as declared; change the bar only via `fableopus-change-control`, in a separate change |
| W6 | Starting phase N+1 with phase N's gate red | Later phases inherit and launder the unproven assumption | Close the gate or record the blocker in `fableopus-decision-log` |

## §P — Promotion protocol

Every phase completion and every §M menu adoption follows this path — no exceptions:

- [ ] Gate commands run; **actual output pasted** (change-control rule N8).
- [ ] Evidence classified on the `fableopus-validation-and-qa` §1 ladder (E1/E2 for
      offline gates, E3 with N + CI for anything model-dependent).
- [ ] Diff classified and gated via `fableopus-change-control` (§M adoptions and
      threshold/budget declarations are `CC-BEHAVIOR`; skill edits are `CC-CHARTER`).
- [ ] Phase status flipped in this file's Phase map — that edit is itself a `CC-CHARTER`
      amendment (change-control §4 full path), which is what makes phase completion
      auditable instead of self-declared.
- [ ] Anything surprising, reverted, or abandoned → `fableopus-decision-log` entry.

## When NOT to use this skill

| You actually need... | Go to |
|---|---|
| Claude API facts: model IDs, prices, params, caching mechanics, stop reasons | `claude-agents-reference` |
| Bootstrap commands, uv/proxy/key traps | `fableopus-build-and-env` |
| Where code lives, layer boundaries, invariants, ADRs | `fableopus-architecture-contract` |
| Triage of a live failure (400/429, cache miss, tool loop) | `fableopus-debugging-playbook` |
| Sample sizes, pass@k, confidence intervals | `fableopus-evidence-and-methodology` |
| Evidence classes, pytest/mocking conventions, threshold registry | `fableopus-validation-and-qa` |
| Cost/token/transcript measurement scripts | `fableopus-diagnostics-and-tooling` |
| Run artifacts, CLI conventions, logging | `fableopus-run-and-operate` |
| Merge/review gates, amending this campaign | `fableopus-change-control` |
| Publicizing a phase/§M result (README result number, benchmark, badge) — public-claims policy | `fableopus-quality-frontier` |
| Recording a dead end or decision | `fableopus-decision-log` |

## Provenance and maintenance

This is a plan authored 2026-07-07 against an empty repo — no phase has run for real.
What WAS executed (this container class: Python 3.11.15, uv 0.8.17, anthropic 0.116.0,
httpx 0.28.1, project-local pytest 9.1.1, jq 1.7): Phase 0's full bootstrap + gate
(scratch project, via the `fableopus-build-and-env` verification of 2026-07-07); the
Phase 1 gate `jq` check against a schema-conformant fixture (true/exit 0) and against an
`input_tokens: 0` fixture (false/exit 1); `transcript_stats.py` on the same fixture
($0.032000, exit 0); the Phase 2 counting loop with a deterministic stand-in (16/20 by
construction — not a real eval); the Phase 3 fault-injection triple, keyless
(3 passed, 1.40s); the Phase 4 `jq` budget check on fixtures (exit 0 within budget,
exit 1 on breach); and SDK-surface checks (`messages.parse`, `count_tokens`,
`with_options`, typed error classes all present on 0.116.0). NOT verified: every "Build
step (candidate)" — the CLI, wrapper, harness, and CI wiring do not exist; live-API
server behaviors are [API-DOC] (cache date 2026-06-24), not re-tested. The §M ranking is
[GENERAL] judgment with zero project data behind it.

One-line re-verification commands:

```bash
uv run python -c "import anthropic; print(anthropic.__version__)"                        # expect 0.116.0
uv run python -c "import anthropic; c=anthropic.Anthropic(api_key='x'); print(hasattr(c.messages,'parse'), hasattr(c.messages,'count_tokens'))"  # expect True True
jq --version                                                                             # expect jq-1.7
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/transcript_stats.py --help  # gate tooling alive, exit 0
env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN uv run pytest -q tests/test_fault_injection.py  # once Phase 3 lands: 3 passed, keyless
grep -n "Status 2026" .claude/skills/fableopus-reliability-campaign/SKILL.md             # phase-map dates: stale statuses need a re-audit
```

If a re-verification command disagrees with this file, or a phase actually completes,
update the affected section with a fresh [VERIFIED <date>] stamp via the
`fableopus-change-control` §4 amendment process.
