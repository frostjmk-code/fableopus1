---
name: fableopus-diagnostics-and-tooling
description: >
  Load when you need to MEASURE something about a fableopus run instead of eyeballing it:
  computing dollar cost from usage tokens ("how much did this run cost?"), analyzing a
  runs/<id>/transcript.jsonl (message counts, token sums, cache hit ratio, stop_reason mix),
  counting tokens for a prompt before sending it, or interpreting any of those numbers
  (e.g. "cache hit ratio is 0 -- why?"). Ships runnable scripts in scripts/. Do NOT load
  for the run-artifact formats themselves (fableopus-run-and-operate), for fixing a
  diagnosed failure (fableopus-debugging-playbook), for Claude API params or the canonical
  price table (claude-agents-reference), or for eval statistics like pass@k and CIs
  (fableopus-evidence-and-methodology).
---

# fableopus — diagnostics and tooling

**Status: CHARTER + working tools.** The repo was empty at charter time (2026-07-07,
zero commits) [VERIFIED 2026-07-07], so there are no historical baselines — but the
scripts in this skill's `scripts/` directory are real: each one was executed against
fixtures in this container on 2026-07-07 (exact commands in Provenance). Conventions
here are initial charter decisions; amending them goes through `fableopus-change-control`.

**The rule this skill exists to enforce: measure, don't eyeball.** Any claim about
cost, tokens, caching, or latency must come from a script run against run artifacts,
not from reading a transcript and guessing. Charter rule (2026-07-07), not incident-derived.

Jargon, defined once:
- **usage fields** — token counters on every API response: `input_tokens`,
  `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` [API-DOC].
- **total prompt tokens** — `input_tokens + cache_creation_input_tokens +
  cache_read_input_tokens` [API-DOC].
- **cache hit ratio** — `cache_read_input_tokens / total_prompt_tokens`, aggregated
  over a transcript. 0 = nothing served from cache; approaching 1 = almost the whole
  prompt is cached reads.
- **run directory / transcript.jsonl** — the `runs/<id>/` artifact convention; its
  schemas are single-homed in `fableopus-run-and-operate`, and these scripts consume them.

---

## 1. Tool inventory

All scripts live in `.claude/skills/fableopus-diagnostics-and-tooling/scripts/`.
`cost_report.py` and `transcript_stats.py` are **stdlib-only** — plain `python3` works,
no venv needed [VERIFIED 2026-07-07]. `uv run python` also works from the repo root,
even before the project is bootstrapped [VERIFIED 2026-07-07]; after bootstrap it uses
the project `.venv`, which is what `token_count.py` needs for the `anthropic` SDK.

| Script | Question it answers | Input | Needs API key? |
|---|---|---|---|
| `cost_report.py` | What did these usage records cost, per model and total? | JSON array or JSONL of usage objects | No |
| `transcript_stats.py` | Is this run healthy? (counts, tokens, cost, cache ratio, wall span) | one `runs/<id>/transcript.jsonl` | No |
| `token_count.py` | Exactly how many tokens is this prompt, for this model? | text / file / stdin | **Yes** (refuses to guess without one) |

Shared exit-code contract (all three scripts) [VERIFIED 2026-07-07]:
`0` = clean result · `1` = partial result, treat numbers as a lower bound (unknown
models, malformed lines, missing usage) · `2` = no result (bad usage, unreadable input,
missing key/SDK). Branch on exit codes in automation, never on parsing output text.

---

## 2. `cost_report.py` — dollar cost from usage records

```bash
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/cost_report.py usage.jsonl
# equivalently:
uv run python .claude/skills/fableopus-diagnostics-and-tooling/scripts/cost_report.py usage.jsonl
```

Accepts [VERIFIED 2026-07-07 against fixtures]:
- JSONL, one flat usage object per line: `{"model": "claude-opus-4-8",
  "input_tokens": 900, "output_tokens": 1100, "cache_creation_input_tokens": 0,
  "cache_read_input_tokens": 4100}`;
- a JSON **array** of the same objects;
- transcript-style lines with a nested `"usage"` dict (so a raw `transcript.jsonl`
  also works, though `transcript_stats.py` tells you more about one).

Flags: `--default-model <id>` prices records missing a `model` field;
`--cache-write-mult 2.0` switches from the 5-minute-TTL write multiplier (1.25, default)
to the 1-hour-TTL one (2.0) [API-DOC]. Both flags executed 2026-07-07.

Output (verified sample — the opus row reproduces the worked example in
`fableopus-run-and-operate` §4, `0.074425`):

```
WARNING: prices hardcoded from the [API-DOC] pack dated 2026-06-24. ...
model                   reqs     input   cache_w   cache_r    output    cost_usd
--------------------------------------------------------------------------------
claude-haiku-4-5           1     50000         0         0      2000    0.060000
claude-mystery-9           1        10         0         0        10    UNPRICED
claude-opus-4-8            2      2100      4100      4100      1450    0.074425
--------------------------------------------------------------------------------
TOTAL (priced only)                                                     0.134425
```

(`claude-mystery-9` is the fixture's deliberately unknown model: it renders as
`UNPRICED`, is excluded from TOTAL, and drives the exit-1 lower-bound warning.)

Cost formula (per model): `(input*P_in + cache_w*P_in*mult + cache_r*P_in*0.10 +
output*P_out) / 1e6` — same formula as `fableopus-run-and-operate` §4 [API-DOC].
The script always prints its price-drift warning; see §6 below. Sonnet 5 intro
pricing ($2/$10 through 2026-08-31 [API-DOC]) is **not** applied — standard $3/$15 is
used, so Sonnet costs are an upper bound during the intro window.

---

## 3. `transcript_stats.py` — one-run health report

```bash
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/transcript_stats.py runs/<id>/transcript.jsonl
```

Consumes the measurement subset (`ts`, `role`, `model`, `stop_reason`, `usage`,
`request_id`) of the `transcript.jsonl` line schema in `fableopus-run-and-operate` §2;
the schema's other fields (`request`, `content`, `duration_s`) are ignored.
Prints [VERIFIED 2026-07-07 against a 2-line fixture]:

| Section | Contents |
|---|---|
| messages | valid line count, malformed-skipped count, counts by `role` |
| stop_reason | distribution over assistant messages (`end_turn`, `tool_use`, `max_tokens`, ...) |
| wall span | last `ts` minus first `ts`, seconds — a span, **not** per-request latency |
| token sums | the four usage fields + `total_prompt_tokens` |
| cache hit ratio | `cache_read / total_prompt` |
| cost | per model + total, using the same dated price table as `cost_report.py` (imported — one copy per skill), `--cache-write-mult` supported |

Verified fixture result: 2 assistant messages → total prompt 10300, cache hit ratio
0.398, cost $0.074425, wall span 14.0s, exit 0. A dirtied copy (1 garbage line, 1
user line without `usage`) → same totals, warnings on stderr, exit 1
[VERIFIED 2026-07-07].

True per-request latency needs request start/end events, which belong in
`runs/<id>/events.jsonl` (`fableopus-run-and-operate` §3). A latency script over
events.jsonl is **planned, not shipped** — do not claim latency numbers from wall span.

---

## 4. `token_count.py` — exact token counts (API-backed)

Claude token counts are model-specific and only `client.messages.count_tokens` is
correct — local tokenizers (tiktoken) undercount Claude by 15–20%+ [API-DOC]. So this
script **refuses to guess**: without `ANTHROPIC_API_KEY` it prints exact usage
instructions to stderr and exits 2, making no API call [VERIFIED 2026-07-07 — this
container has no key, and the no-key path was executed].

```bash
# no key -> instructions + exit 2 (safe to run anywhere):
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/token_count.py --text "hello"

# with a key, inside the bootstrapped project (needs the anthropic SDK -> uv run):
export ANTHROPIC_API_KEY=sk-ant-...   # key handling: fableopus-build-and-env
uv run python .claude/skills/fableopus-diagnostics-and-tooling/scripts/token_count.py \
    --model claude-opus-4-8 path/to/prompt.txt        # or --text "..." or '-' for stdin
```

Verified degradation paths (2026-07-07): no key → exit 2 with instructions; key set
but SDK not importable (system python3) → exit 2 with a `uv run` pointer. The
**success path is a candidate — verify on first use with a real key**; it cannot be
executed in this key-less container. It counts the text as a single user message; for
counts including system prompts/tools, call `count_tokens` directly per
`claude-agents-reference`.

---

## 5. Interpretation guide — what the numbers mean

No project baselines exist yet (empty repo at charter). Thresholds below are
[GENERAL] engineering judgment + [API-DOC] mechanics, flagged per row. First real
runs establish actual baselines; promote them via `fableopus-validation-and-qa`.

| Metric | Healthy looks like | Suspect looks like | First action |
|---|---|---|---|
| cache hit ratio | rises toward the total-prompt share of your stable prefix after request 1 in multi-turn/agent runs [GENERAL] | ≈0 despite a repeated prefix | `fableopus-debugging-playbook` cache-miss row. Mechanics [API-DOC]: `cache_control` breakpoint present? prefix ≥4096 tokens (Opus 4.8 minimum)? timestamps/UUIDs/unsorted `json.dumps` churning the prefix? 5m TTL expired between calls? |
| `cache_creation` vs `cache_read` | writes early, reads after | writes on *every* request, reads ≈0 — paying 1.25× repeatedly for a cache never hit | Same playbook row; the prefix is changing between requests. Verify with `response.usage.cache_read_input_tokens` [API-DOC] |
| stop_reason mix | dominated by `end_turn` + `tool_use` | any `max_tokens` (truncation) or `model_context_window_exceeded`; `refusal` present | `max_tokens`: raise the limit / stream (`claude-agents-reference`). `refusal`: inspect `stop_details` [API-DOC]. `pause_turn`: resume by re-sending, it is not an error [API-DOC]. Triage: `fableopus-debugging-playbook` |
| `input_tokens` per message over the run | roughly flat once the system prefix is cached | monotonically ballooning | Context bloat — apply context-management patterns in `claude-agents-reference` |
| cost split input vs output | task-dependent | output-dominated when you expected short answers (output is 5× input price on every listed model [API-DOC]) | Cap `max_tokens`; consider `output_config.effort` (`claude-agents-reference`) |
| per-model rows | only models you chose on purpose | an unexpected model, or `UNPRICED` | Wrong `--model` flag or price-table drift → §6 |
| script exit code | 0 | 1 (malformed lines / missing usage) | The transcript **writer** is broken — fix against `fableopus-run-and-operate` §2 before trusting any totals |
| wall span | matches `summary.json` `wall_time_s` roughly | wildly different | Clock or buffering bug in the run loop; check `events.jsonl` ordering |

Reading order when a run looks expensive: `transcript_stats.py` first (is cost real,
and is it cache misses, output verbosity, or context bloat?), then the matching
playbook row, then fix, then re-measure. Never "fix" before measuring twice. Charter rule.

---

## 6. Price drift protocol

The **single home** for the price table is `claude-agents-reference`. The scripts
here carry a *hardcoded, dated copy* (`PRICES`, `PRICES_DATE = "2026-06-24"` in
`cost_report.py`; `transcript_stats.py` imports it — one copy per skill) purely so
they run standalone, and every run prints a drift warning saying exactly that.

When prices change: update `claude-agents-reference` first, then the `PRICES` dict
and `PRICES_DATE` in `cost_report.py`, in the same change (`fableopus-change-control`
gates it). An `UNPRICED` row or a price mismatch against the reference skill is the
drift alarm.

---

## 7. Adding a new diagnostic script (checklist)

- [ ] Lives in this skill's `scripts/`; stdlib-only, or degrades to instructions +
      exit 2 when a dependency/key is missing (pattern: `token_count.py`).
- [ ] Honors the exit-code contract (§1) — partial data is exit 1, never a silent 0.
- [ ] Reads the canonical artifact formats (`fableopus-run-and-operate`) rather than
      inventing a new one.
- [ ] Any volatile constant (prices, model IDs) is dated in-source and prints a drift
      warning.
- [ ] **Executed against a fixture before shipping**, with the exact command added to
      Provenance below. Unexecuted scripts do not ship. Charter rule (2026-07-07).
- [ ] Never prints secrets; never requires a key just to show `--help`.

---

## When NOT to use this skill

| If the task is... | Use instead |
|---|---|
| Defining/changing `transcript.jsonl`, `summary.json`, `events.jsonl`, logging or run-dir conventions | `fableopus-run-and-operate` |
| Fixing a failure these tools surfaced (cache misses, rate limits, tool loops, truncation) | `fableopus-debugging-playbook` |
| Claude API parameters, model IDs, the canonical price table, caching mechanics | `claude-agents-reference` |
| Env/bootstrap, installing the SDK, `ANTHROPIC_API_KEY` handling | `fableopus-build-and-env` |
| Eval statistics: sample sizes, pass@k, confidence intervals, hypothesis discipline | `fableopus-evidence-and-methodology` |
| Deciding whether measured artifacts count as evidence / golden | `fableopus-validation-and-qa` |
| Amending any convention or the price-table copy here | `fableopus-change-control` |

---

## Provenance and maintenance

All scripts were written and **executed in this container on 2026-07-07** against
fixtures in the session scratchpad (`diag-fixtures/`: a 5-line usage JSONL with an
unknown model + a garbage line, a 2-object JSON array, a 2-line `transcript.jsonl`
carrying the `fableopus-run-and-operate` §2 measurement subset (re-run 2026-07-08
against a fixture carrying the full §2 schema including `request`/`content`/`duration_s`:
identical totals, exit 0), a dirtied transcript, an empty
file). Interpreters: system Python 3.11.15, uv 0.8.17; `ruff check scripts/` passed
(system ruff 0.15.8) [VERIFIED 2026-07-07].

Executed test matrix (`$S` = this skill's `scripts/`, `$FX` = fixture dir):

| Command executed 2026-07-07 | Observed |
|---|---|
| `python3 $S/cost_report.py $FX/usage_sample.jsonl` | per-model table; opus rows → `0.074425` (matches `fableopus-run-and-operate` §4 worked example); `UNPRICED` + malformed warnings; exit 1 |
| `python3 $S/cost_report.py $FX/usage_sample.json` | JSON-array form; sonnet 1M in/100K out → `4.500000`; exit 0 |
| `python3 $S/cost_report.py $FX/transcript.jsonl` | nested-`usage` lines accepted; exit 0 |
| `python3 $S/cost_report.py /nonexistent.jsonl` | clear error; exit 2 |
| `python3 $S/cost_report.py --default-model claude-haiku-4-5 $FX/nomodel.jsonl` | model-less record priced; exit 0 |
| `python3 $S/transcript_stats.py $FX/transcript.jsonl` | totals 2100/1450/4100/4100, prompt 10300, ratio 0.398, cost 0.074425, span 14.0s; exit 0 |
| `python3 $S/transcript_stats.py --cache-write-mult 2.0 $FX/transcript.jsonl` | 1h-TTL cost `0.089800`; exit 0 |
| `python3 $S/transcript_stats.py $FX/dirty.jsonl` | warnings for 1 malformed + 1 usage-less line; exit 1 |
| `python3 $S/transcript_stats.py $FX/empty.jsonl` | clear error; exit 2 |
| `env -u ANTHROPIC_API_KEY python3 $S/token_count.py --text "hello"` | usage instructions on stderr, no API call; exit 2 |
| `env ANTHROPIC_API_KEY=sk-ant-fake python3 $S/token_count.py --text "hello"` | SDK-missing message with `uv run` pointer; exit 2 |
| `uv run python $S/cost_report.py $FX/usage_sample.json` (repo root, no pyproject yet) | identical output; exit 0 |

**Not verified (labeled, do not treat as tested):** the `token_count.py` success path
(no API key exists in this container) — candidate until first run with a real key;
and the prices themselves, which are [API-DOC] cache-date 2026-06-24, not live-checked.

One-line re-verification commands:

```bash
python3 --version                          # expect 3.11.x; scripts assume >=3.10 syntax
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/cost_report.py --help   # smoke: exits 0
python3 -c "import sys; sys.path.insert(0,'.claude/skills/fableopus-diagnostics-and-tooling/scripts'); import cost_report as c; print(c.PRICES_DATE, c.PRICES)"  # diff against claude-agents-reference table
env -u ANTHROPIC_API_KEY python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/token_count.py --text x; test $? -eq 2 && echo no-key-path-ok
ruff check .claude/skills/fableopus-diagnostics-and-tooling/scripts/
```
