---
name: fableopus-run-and-operate
description: >
  Load when running or operating the fableopus app: invoking the CLI (uv run fableopus /
  uv run python -m fableopus), deciding where a run's output must land, creating or reading
  runs/<timestamp>-<slug>/ artifacts (transcript.jsonl, config.json, summary.json), wiring
  logging (stderr vs files), or checking where a run's cost number is recorded (the
  summary.json estimated_cost_usd schema). Do NOT load for computing the dollar cost of an
  existing run or transcript — "how much did this run cost?" belongs to
  fableopus-diagnostics-and-tooling — nor for environment setup or dependency installs
  (fableopus-build-and-env), measurement/diagnosis scripts and transcript analysis tooling
  (fableopus-diagnostics-and-tooling), or Claude API parameter details (claude-agents-reference).
---

# fableopus — run and operate

**Status: CHARTER.** The app does not exist yet — the repo was empty at charter time
(2026-07-07, zero commits) [VERIFIED 2026-07-07]. Every convention below is an *initial
charter decision made 2026-07-07*, not derived from incidents or operating experience.
The mechanics (commands, formats, snippets) were executed and verified in this container
class on 2026-07-07 unless labeled otherwise. Amending any convention here goes through
`fableopus-change-control`.

Jargon used below, defined once:
- **run** — one top-level invocation of the app from start to exit.
- **run directory** — the `runs/<id>/` folder that a run writes its artifacts into.
- **usage fields** — the token counters the Claude API returns on every response
  (`input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`) [API-DOC].

---

## 1. Entrypoint convention (charter)

Two equivalent invocations. Both MUST resolve to the same `main()`:

```bash
uv run fableopus <command> [args] [--flags]        # console script (preferred)
uv run python -m fableopus <command> [args] [--flags]  # module form (always works, even if scripts table drifts)
```

Always invoke through `uv run` — it uses the project-local `.venv` and auto-creates it
if missing [VERIFIED 2026-07-07, see `fableopus-build-and-env` for the bootstrap].

What makes the two forms work (both mechanics verified 2026-07-07 in a scratch project
with the identical `uv init --package` src-layout; the repo itself has no code yet):

| Form | Requires | Charter wiring |
|---|---|---|
| `uv run fableopus` | `[project.scripts]` entry in `pyproject.toml` | `fableopus = "fableopus:main"` |
| `uv run python -m fableopus` | `src/fableopus/__main__.py` | `from fableopus import main` + `if __name__ == "__main__": main()` |

### Argument anatomy (charter)

```
fableopus <command> [target] [--model ID] [--run-slug SLUG] [--config-override K=V ...] [-v|-q]
```

| Part | Rule (all charter, 2026-07-07) |
|---|---|
| `<command>` | Required verb (`run`, `chat`, `eval`, ... — catalog starts empty; grows via `fableopus-change-control`) |
| `[target]` | Positional input the command acts on (task file, prompt, dataset path) |
| `--model` | Exact model ID only, no date suffixes; model selection guidance lives in `claude-agents-reference` |
| `--run-slug` | Overrides the slug part of the run directory name (see §2) |
| `-v` / `-q` | Adjusts stderr log level only; never changes what lands in run files |
| Config vs flags | Durable settings belong in the config system (`fableopus-config-and-flags`); flags are per-invocation overrides only |

Exit codes (charter, [GENERAL] convention): `0` success, `1` run failed, `2` bad
usage/config. Scripts and CI must branch on exit code, never on parsing stderr text.

---

## 2. Run artifact convention (charter)

**Every invocation writes a run directory** — no silent runs. This is the operational
backbone: cost tracking (§4), debugging (`fableopus-debugging-playbook`), and evals
(`fableopus-validation-and-qa`) all read these artifacts.

### Naming

```
runs/<UTC-timestamp>-<slug>/
runs/20260707T094233Z-smoke-test/     # example, created and verified 2026-07-07
```

- Timestamp: `date -u +%Y%m%dT%H%M%SZ` — basic ISO 8601, UTC, no colons (path-safe),
  so lexicographic sort == chronological order [VERIFIED 2026-07-07].
- Slug: lowercase `[a-z0-9-]`, max 40 chars, describes intent (`smoke-test`,
  `eval-baseline`). Charter rule.
- Latest run: `ls -1d runs/*/ | sort | tail -1` [VERIFIED 2026-07-07].
- `runs/` is untracked scratch output — charter intent: add a `runs/` line to
  `.gitignore` at bootstrap (the uv-generated `.gitignore` does not cover it; bootstrap
  home: `fableopus-build-and-env`). Promoting a run into the golden/certified set is
  `fableopus-validation-and-qa` territory. Charter rule.

### Required contents

| File | Contents | Written when |
|---|---|---|
| `transcript.jsonl` | One JSON object **per API round-trip** — request params (minus secrets), full raw response content, usage fields, timing (schema below) | Appended after every API response |
| `config.json` | Snapshot of the fully resolved config for this run, **secrets redacted** (config system: `fableopus-config-and-flags`) | Once, at run start |
| `events.jsonl` | Structured app events (machine log stream, see §3) | Throughout the run |
| `summary.json` | Cost / latency / token totals (schema below) | Once, at run end — **also on failure** (partial totals + `"exit_status": "error"`) |

### `transcript.jsonl` line schema (charter; **single home** for the format — usage/response field names match the API [API-DOC])

This section is the single home for the transcript line format. `fableopus-architecture-contract`
D5 pins WHAT every line must capture (request params minus secrets, full raw response content,
all four usage fields, `stop_reason`, `_request_id`, wall-clock timing); this schema pins the
field names and shapes. Amend both files in the same change set (`fableopus-change-control`).

```json
{"ts": "2026-07-07T09:42:09Z", "duration_s": 3.4, "role": "assistant",
 "model": "claude-opus-4-8", "stop_reason": "end_turn",
 "request": {"max_tokens": 4096, "output_config": {"effort": "high"},
             "messages": [{"role": "user", "content": "..."}]},
 "content": [{"type": "text", "text": "..."}],
 "usage": {"input_tokens": 900, "output_tokens": 1100,
           "cache_creation_input_tokens": 0, "cache_read_input_tokens": 4100},
 "request_id": "req_011AAAB"}
```

Rules:
- **One line per API round-trip** (request sent + response received) — user/tool turns do
  not get their own lines; they travel inside the round-trip's `request.messages`.
- `request` is the request as sent, **secrets stripped** (no key/auth material). `model`
  is hoisted to the top level for cheap grouping and not repeated inside `request`.
- `content` is the full raw `response.content` array, verbatim — never a text projection
  (mitigation for the pre-run schema bet: `fableopus-architecture-contract` known-weak #2).
- `duration_s` is wall-clock seconds from request sent to final response received.
- Copy `usage` verbatim from `response.usage`; every response also carries
  `response._request_id` — always record it, it is what Anthropic support needs [API-DOC].
- Append-only. Never rewrite past lines.
- Total prompt tokens for a round-trip = `input_tokens + cache_creation_input_tokens +
  cache_read_input_tokens` [API-DOC].
- The measurement scripts in `fableopus-diagnostics-and-tooling` read only the subset
  `{ts, role, model, stop_reason, usage, request_id}` and ignore the other fields
  [VERIFIED 2026-07-08: both scripts run unchanged, same totals, against a fixture
  carrying the full schema above].

### `summary.json` schema (charter; example verified parseable 2026-07-07)

```json
{
  "run_id": "20260707T094233Z-smoke-test",
  "model": "claude-opus-4-8",
  "requests": 2,
  "input_tokens": 2100,
  "output_tokens": 1450,
  "cache_creation_input_tokens": 4100,
  "cache_read_input_tokens": 4100,
  "total_prompt_tokens": 10300,
  "estimated_cost_usd": 0.074425,
  "wall_time_s": 14.2,
  "exit_status": "ok"
}
```

`estimated_cost_usd` is always labeled *estimated* — computed client-side from §4,
not fetched from billing.

---

## 3. Logging convention (charter)

One rule: **stderr is for humans, files are for machines, stdout is for the result.**

| Stream | Audience | Format | Never contains |
|---|---|---|---|
| stdout | Pipes / calling scripts | The run's result payload only | Log lines, progress, banners |
| stderr | Humans watching the run | `%(asctime)s %(levelname)s %(name)s: %(message)s` | Anything a script must parse |
| `runs/<id>/events.jsonl` | Tools, later analysis | One JSON object per line | Free-form prose |
| `runs/<id>/transcript.jsonl` | Cost/eval tooling | §2 schema | App-internal events (those go to events.jsonl) |

Reference wiring (executed and verified 2026-07-07 — stdout stayed clean, stderr got
the human line, `events.jsonl` got pure JSON that `jq` parses):

```python
import json, logging, sys

human = logging.StreamHandler(sys.stderr)  # humans read stderr
human.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))

machine = logging.FileHandler(f"{run_dir}/events.jsonl")  # machines read the file
machine.setFormatter(logging.Formatter("%(message)s"))    # required: without an explicit
# formatter, basicConfig stamps "LEVEL:name:" prefixes into the file and breaks jq
# [VERIFIED 2026-07-07 — observed exactly this failure before adding the formatter]

logging.basicConfig(level=logging.INFO, handlers=[human, machine])
log = logging.getLogger("fableopus.run")

def event(**fields):  # one JSON object per line
    log.info(json.dumps(fields))
```

Charter rules:
- Secrets (API keys, tokens) never appear on any stream or file. Key handling:
  `fableopus-build-and-env`.
- `-v`/`-q` moves the stderr handler's level only; file handlers stay at INFO so
  artifacts are complete regardless of verbosity.
- Logger names are dotted under the `fableopus.` root (`fableopus.run`,
  `fableopus.tools`).

---

## 4. Cost tracking in operation

Compute per-run cost from the usage fields in `transcript.jsonl`. **The price table's
single home is `claude-agents-reference`** — pull current per-1M-token prices from
there; do not hardcode prices anywhere else in the repo.

Formula (multipliers are [API-DOC], cache date 2026-06-24):

```
cost_usd = ( input_tokens                 * P_in
           + cache_creation_input_tokens  * P_in * 1.25    # 5-minute-TTL cache write; 1h TTL is 2.0x
           + cache_read_input_tokens      * P_in * 0.10    # cache read
           + output_tokens                * P_out
           ) / 1_000_000
```

Step 1 — roll up usage across the transcript (executed 2026-07-07 against a sample
transcript; `jq` 1.7 is preinstalled in this container class [VERIFIED 2026-07-07]):

```bash
jq -s '{requests: length,
        input_tokens: (map(.usage.input_tokens) | add),
        output_tokens: (map(.usage.output_tokens) | add),
        cache_creation_input_tokens: (map(.usage.cache_creation_input_tokens) | add),
        cache_read_input_tokens: (map(.usage.cache_read_input_tokens) | add)}' \
   runs/<id>/transcript.jsonl
```

Step 2 — apply the formula with the shipped script. The reference implementation is
`cost_report.py` in `fableopus-diagnostics-and-tooling` (its single home) — do not write
ad-hoc cost code or restate prices here:

```bash
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/cost_report.py runs/<id>/transcript.jsonl
# per-model cost table + total; the script carries a dated price copy and prints a
# drift warning (protocol: fableopus-diagnostics-and-tooling §6). Executed 2026-07-08
# against a 2-line §2-schema transcript -> claude-opus-4-8 cost 0.074425, exit 0
# [VERIFIED 2026-07-08].
```

Operational rules (charter):
- The app computes this at run end and writes it to `summary.json` as
  `estimated_cost_usd`. If a run dies mid-flight, recompute from `transcript.jsonl` —
  that is why the transcript is append-only per response, not buffered.
- Multi-model runs: group transcript lines by their `model` field and price each group
  separately before summing.
- To *predict* cost before a run, use `client.messages.count_tokens(...)` — never
  tiktoken, which undercounts Claude tokens by 15–20%+ [API-DOC].
- Deeper analysis (cost per phase, latency percentiles, cache-hit-rate audits) is
  `fableopus-diagnostics-and-tooling` — it ships the runnable scripts; this skill only
  fixes the artifact formats those scripts consume.

---

## 5. What output lands where (charter summary table)

| Output | Destination | Consumer | Format |
|---|---|---|---|
| Final result payload | stdout | Pipes, calling scripts | Command-defined (pipe-safe) |
| Human-readable progress/logs | stderr | Person watching | `asctime level name: message` |
| Every API round-trip (request params, response content, usage) | `runs/<id>/transcript.jsonl` | Cost/eval/debug tooling | JSONL, §2 schema |
| Resolved config (secrets redacted) | `runs/<id>/config.json` | Reproduction, diffing runs | JSON |
| App-internal events | `runs/<id>/events.jsonl` | Tooling, later analysis | JSONL, one object/line |
| Cost/latency/token totals | `runs/<id>/summary.json` | Dashboards, quick triage | JSON, §2 schema |
| Success/failure signal | Exit code | Scripts, CI | `0`/`1`/`2` |

Checklist for adding any new output (charter):
- [ ] It has exactly one destination from the table above (extend the table via
      `fableopus-change-control` if none fits).
- [ ] It does not put log noise on stdout or machine data on stderr.
- [ ] If it contains usage fields, it does not fork a second cost-accounting format —
      `transcript.jsonl` stays the single source for cost.

---

## When NOT to use this skill

| If the task is... | Use instead |
|---|---|
| Creating the venv, installing deps, uv bootstrap, API key setup | `fableopus-build-and-env` |
| Writing/running measurement scripts, inspecting transcripts, latency/token analysis | `fableopus-diagnostics-and-tooling` |
| Claude API parameters, model IDs, the price table, agent-loop patterns | `claude-agents-reference` |
| Adding or changing a config setting | `fableopus-config-and-flags` |
| Deciding whether a run's artifacts count as evidence / golden | `fableopus-validation-and-qa` |
| A run failed and you are triaging why | `fableopus-debugging-playbook` |
| Changing any convention in this file | `fableopus-change-control` |

---

## Provenance and maintenance

All conventions above are charter decisions dated 2026-07-07 (empty repo, no operating
history). Verified mechanics, and how to re-verify each in one line:

| Claim | Verified how (2026-07-07) | Re-verify with |
|---|---|---|
| Console-script + `python -m` both reach `main()` | Ran both forms in a scratch `uv init --package` project with a `[project.scripts]` entry and `__main__.py` | `uv run fableopus --help && uv run python -m fableopus --help` (once the package exists) |
| Timestamp format is path-safe and sort-stable | `date -u +%Y%m%dT%H%M%SZ` → `20260707T094233Z`; `ls -1d runs/*/ \| sort \| tail -1` picked the newest | `date -u +%Y%m%dT%H%M%SZ` |
| Logging split (clean stdout / human stderr / JSON file) | Executed the §3 snippet; confirmed each stream's content and `jq`-parsed `events.jsonl` | rerun the §3 snippet and `jq . runs/<id>/events.jsonl` |
| jq roll-up + cost via `cost_report.py` | §4 step 1 (jq) executed 2026-07-07; step 2 re-executed 2026-07-08 with `cost_report.py` and `transcript_stats.py` against a 2-line full-schema (§2) transcript → `0.074425`, exit 0, extra fields (`request`/`content`/`duration_s`) ignored | rerun §4 steps on any transcript |
| jq available | `jq --version` → `jq-1.7` | `jq --version` |
| uv available / `uv run` behavior | `uv --version` → 0.8.17; see `fableopus-build-and-env` | `uv --version` |
| Prices & usage-field semantics | [API-DOC] pack, cache date 2026-06-24 — single home `claude-agents-reference` | re-check the official pricing docs; update `claude-agents-reference` first, then the script price copy per `fableopus-diagnostics-and-tooling` §6 — nothing in this file hardcodes prices |

Unverifiable at charter time (labeled, do not treat as tested): the `fableopus` package,
its `[project.scripts]` entry, the command catalog, and the exit-code discipline — all
are **candidate conventions until the first real implementation lands** and must be
re-verified against the actual code then.
