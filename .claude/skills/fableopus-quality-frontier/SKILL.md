---
name: fableopus-quality-frontier
description: >-
  Where this repo could push past common agent-product practice — five candidate frontier
  problems (trustworthy nondeterministic evals, evidence-based cost/quality model routing,
  silent-degradation detection, prompt-change regression safety, cache-efficiency as a
  first-class metric) with first steps and falsifiable milestones — plus the binding policy
  on what may ever be claimed publicly about fableopus results. Load when asking "what could
  this project do that the field doesn't?", scoping an ambition/quality initiative, or BEFORE
  writing any public-facing claim (README result, blog post, benchmark number, badge, talk).
  Do NOT load for day-to-day build sequencing and phase gates (fableopus-reliability-campaign),
  eval statistics math (fableopus-evidence-and-methodology), merge gates themselves
  (fableopus-change-control), or Claude API facts (claude-agents-reference).
---

# fableopus quality frontier: candidate problems and the external-claims policy

**STATUS: 100% CANDIDATE / OPEN (2026-07-07). NOTHING HERE HAS BEEN ACHIEVED.** The repo
had zero commits at charter time [VERIFIED 2026-07-07]. Every "frontier problem" below is
a pre-declared target, not a record. Commands marked [VERIFIED 2026-07-07] were executed
in this container against fixtures or shipped scripts — never against a live agent,
because none exists. Do not cite this file as evidence that any milestone was reached.

## 0. How to read this file

Each frontier problem F1–F5 has exactly four parts:

| Part | What it is | Label discipline |
|---|---|---|
| Gap | Why common agent-product practice falls short | Always [GENERAL] — field observation, not project experience |
| Asset | What THIS repo already has that makes the problem attackable | Must point at a real skill/script/charter rule |
| First 3 steps | Concrete commands/files in this repo, in order | Executed ones say [VERIFIED 2026-07-07]; the rest say "candidate" |
| Result milestone | A falsifiable "you have a result when..." condition | Must be checkable by command output, never by opinion |

Rules (charter, 2026-07-07 — not incident-derived):

1. A problem's status may flip from "open" to anything else ONLY via the milestone
   condition plus the `fableopus-change-control` amendment path (`CC-CHARTER`). No
   self-declared progress.
2. Frontier work never bypasses the campaign: any code it needs is built through the
   `fableopus-reliability-campaign` phases and gated normally.
3. If a milestone is attempted and missed, that is a result too — record it in
   `fableopus-decision-log` instead of quietly re-trying.

## 1. Frontier problem index

| # | Problem | Depends on campaign phase | Status 2026-07-07 |
|---|---|---|---|
| F1 | Trustworthy evaluation of nondeterministic agents | 2 | candidate — open |
| F2 | Cost/quality model routing with evidence | 2 | candidate — open |
| F3 | Silent-degradation detection across model/prompt drift | 2 | candidate — open |
| F4 | Prompt-change regression safety | 2 | candidate — open |
| F5 | Cache-efficiency engineering as a first-class metric | 1 | candidate — open |

## F1 — Trustworthy evaluation of nondeterministic agents

**Gap** [GENERAL]. Dominant practice is single-run/eyeball culture: run the agent once,
read the transcript, declare it working. Results are reported without sample size,
without confidence intervals, and without pre-declared pass criteria, so "95% reliable"
usually means "the demo worked". Regressions and improvements of 10–20 points are
routinely invisible inside single-run noise.

**This repo's asset.** A greenfield measurement-first charter: eyeballing (E0) was ruled
inadmissible before the first line of product code existed (`fableopus-validation-and-qa`
§1), thresholds must be declared before scored runs (§5 registry), the statistics have a
single home with a shipped, runnable script (`fableopus-evidence-and-methodology`,
`scripts/evalstats.py`), and the campaign floor is n ≥ 20 runs per golden task
(`fableopus-reliability-campaign` Phase 2). There is no legacy of untested claims to
grandfather in.

**First 3 steps in this repo:**

1. Build the Phase 2 eval harness and 3–5 golden tasks exactly per
   `fableopus-reliability-campaign` (candidate — harness unbuilt as of 2026-07-07).
2. Before any scored run, pick N from the half-width table and declare the registry row
   (`fableopus-validation-and-qa` §5):
   ```bash
   python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py table
   # prints Wilson CI half-widths for n=10/20/50/100 at p=0.5 and 0.9   [VERIFIED 2026-07-07]
   ```
3. Score each task as a rate with a CI, never a verdict:
   ```bash
   python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py ci 16 20
   # -> "pass rate 16/20 = 0.800; Wilson 95% CI [0.584, 0.919] (half-width 0.168)"   [VERIFIED 2026-07-07]
   ```

**You have a result when...** at least 3 golden tasks each have (a) a threshold row dated
BEFORE their runs, (b) a measured pass rate at n ≥ 20 with a Wilson CI, and (c) a second
session/agent, following only committed instructions, reproduces each pass rate within
the stated CI. **Falsified if** the reproduction lands outside the CI, or any registry
row postdates its runs.

## F2 — Cost/quality model routing with evidence

**Gap** [GENERAL]. Model selection in most agent products is vibes-plus-default: teams
pick the flagship model, never measure whether a cheaper model meets their actual bar on
their actual tasks, and "we route to a smaller model" claims ship without same-task,
same-N comparisons. Cost is discovered on the invoice, not engineered.

**This repo's asset.** Dated model IDs and prices have a single home
(`claude-agents-reference` §1 [API-DOC, cache 2026-06-24] — pull numbers from there,
never restate them); per-run cost is computable today from transcripts
via shipped scripts (`fableopus-diagnostics-and-tooling`); routing is already a
pre-declared menu item with adoption obligations (`fableopus-reliability-campaign` §M
rank 3), so the decision path exists before the temptation does; the model axis is a
config setting per `fableopus-config-and-flags`, not a code edit.

**First 3 steps in this repo:**

1. After the F1 milestone (never before): run the SAME golden set at the declared N per
   model under comparison, changing only the model ID via config (candidate — requires
   the Phase 2 harness).
2. Compare pass rates with the pre-declared decision rule, not by eye:
   ```bash
   python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py compare 17 20 11 20
   # -> "A: 17/20 = 0.850  B: 11/20 = 0.550  z = -2.07  -> significant at 95%"
   #    plus a small-sample warning when n*p < 5 — heed it, increase N   [VERIFIED 2026-07-07]
   ```
3. Compute the per-model dollar cost from each arm's transcripts:
   ```bash
   python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/cost_report.py runs/<id>/transcript.jsonl
   # per-model table + total; fixture run printed cost_usd 0.054500, exit 0   [VERIFIED 2026-07-07]
   ```
   Then report cost-per-passing-task per model (cost ÷ passes), dated.

**You have a result when...** a routing decision table exists with, per model: pass rate
+ CI at the declared N on identical tasks, measured $ cost, and a verdict from a decision
rule written down before the runs (`fableopus-evidence-and-methodology`); the adopted
route is recorded as an ADR (`fableopus-architecture-contract`) with the numbers attached.
**Falsified if** the "cheaper" route fails non-inferiority under the pre-declared rule,
or the comparison used different tasks/N per arm.

## F3 — Silent-degradation detection across model/prompt drift

**Gap** [GENERAL]. Deployed agents degrade silently: provider-side model updates, SDK
bumps, and accumulated prompt edits shift behavior with no diff to review. Most teams
have no baseline to compare against and learn about degradation from user complaints —
weeks late, cause unattributable.

**This repo's asset.** Append-only run artifacts with usage and stop reasons per
round-trip (`fableopus-run-and-operate` §2 schema), a certified-golden-artifact protocol
for offline conformance (`fableopus-validation-and-qa` §4 — inventory honestly empty at
charter time), pre-declared thresholds that make "degraded" a computable predicate rather
than a feeling, and `fableopus-decision-log` so each detected drift becomes archaeology
instead of folklore.

**First 3 steps in this repo:**

1. Certify one golden transcript per `fableopus-validation-and-qa` §4 the moment Phase 1
   produces a real run (candidate — nothing to certify yet).
2. Stand up a canary: re-run the golden set at the declared N on a fixed cadence with a
   PINNED config (model ID, effort, prompts), appending each window's `pass/n` to a
   dated ledger file, e.g. `evals/canary-ledger.jsonl` (candidate — no CI/scheduler
   exists; cadence choice is a `CC-BEHAVIOR` declaration via `fableopus-change-control`).
3. Gate each window against the baseline window statistically, not by eye:
   ```bash
   python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py compare 17 20 11 20
   # baseline=17/20 vs current=11/20 -> "significant at 95%" = drift alarm   [VERIFIED 2026-07-07]
   ```

**You have a result when...** the canary (a) stays green over several consecutive
unchanged-config windows AND (b) turns red on a deliberately injected degradation (e.g.
a sabotaged prompt or a swapped model ID) at the declared significance — both
demonstrated with pasted outputs. A detector that has never fired on a seeded fault is
unproven, same logic as the Phase 4 red-gate rule in `fableopus-reliability-campaign`.
**Falsified if** the seeded fault stays green, or unchanged config alarms repeatedly
(false-positive rate makes it ignorable).

## F4 — Prompt-change regression safety

**Gap** [GENERAL]. Prompt edits are the highest-leverage behavior changes in an LLM
product and the least-gated: they are diffed as prose ("copy tweak"), merged without any
before/after measurement, and are unattributable after the fact because prompts are
scattered through code. CI that would block a broken function happily passes a broken
prompt.

**This repo's asset.** `fableopus-change-control` already classifies ANY prompt-text
edit as `CC-BEHAVIOR` — requiring before/after eval numbers with stated N and method —
and it did so from commit zero, so 100% of prompt changes in this repo's history can be
gated (no legacy exemptions to argue about). Pasted-output evidence (rule N8) and the
separate-change rule for thresholds close the usual loopholes.

**First 3 steps in this repo:**

1. Keep every prompt in dedicated, importable string constants (single module or
   `prompts/` files) per `fableopus-architecture-contract`, so a prompt diff is
   mechanically detectable — e.g. changed files under a known path, or a recorded
   content hash (candidate — layout decision goes through that skill):
   ```bash
   sha256sum src/fableopus/prompts.py   # candidate path; sha256sum itself works in this container [VERIFIED 2026-07-07]
   ```
2. On any prompt diff, run the affected golden tasks at the declared N on BOTH sides of
   the change (candidate — requires the Phase 2 harness) and compare:
   ```bash
   python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py compare <x_before> <n> <x_after> <n>
   ```
3. Paste both outputs into the PR body (change-control rule N8). If the edit was meant
   to IMPROVE a metric, the predicted direction must be written down before the runs
   (`fableopus-evidence-and-methodology` hypothesis discipline). Threshold moves ride in
   a separate change, never with the prompt edit.

**You have a result when...** two demonstrations exist with pasted outputs: (a) a
deliberately regressive prompt edit is BLOCKED by the gate (significant measured drop at
the declared N), and (b) a genuinely neutral edit passes it. One without the other proves
nothing — a gate that blocks everything is as useless as one that blocks nothing.
**Falsified if** the regressive edit passes, or any prompt edit reaches main without its
before/after numbers.

## F5 — Cache-efficiency engineering as a first-class metric

**Gap** [GENERAL]. Prompt caching is typically enabled once and forgotten: hit ratios go
unmeasured, silent invalidators (timestamps, UUIDs, unsorted serialization in the prefix)
quietly destroy the cache, and teams pay full price for months without noticing, because
no dashboard treats cache-read share as a tracked quality metric.

**This repo's asset.** The transcript schema records all four usage fields per
round-trip (`fableopus-run-and-operate` §2), and a shipped script already computes the
per-run hit ratio — this works TODAY against any schema-conformant transcript; caching
mechanics and pricing multipliers (reads ≈0.1×, writes ≈1.25×/2×; 4096-token minimum
cacheable prefix on Opus 4.8) have a single dated home [API-DOC via
`claude-agents-reference`]; Phase 4 budgets give hit-ratio floors a natural enforcement
point.

**First 3 steps in this repo:**

1. Verify the intended stable prefix actually clears the 4096-token Opus 4.8 minimum
   before adding breakpoints (requires a live API key — this is a metered call):
   ```bash
   python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/token_count.py <prefix-file> --model claude-opus-4-8
   # exact server-side count; never tiktoken   (interface [VERIFIED 2026-07-07]; live call not run — no key in this container)
   ```
2. Place `cache_control={"type": "ephemeral"}` per `claude-agents-reference`, run the
   same call twice, and demand `cache_read_input_tokens > 0` on request 2 (candidate —
   requires Phase 1 wrapper; triage of a zero via `fableopus-debugging-playbook`).
3. Make hit ratio a per-run recorded number, not a vibe:
   ```bash
   python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/transcript_stats.py runs/<id>/transcript.jsonl
   # prints "cache hit ratio: <r>  (cache_read / total_prompt)" — fixture printed 0.422, exit 0   [VERIFIED 2026-07-07]
   ```

**You have a result when...** (a) cacheable workloads carry a pre-declared hit-ratio
floor enforced like a Phase 4 budget, (b) the measured $ delta from caching on a real
golden-set run is recorded with its price date, and (c) a seeded silent invalidator (a
timestamp injected into the prefix) demonstrably drags the ratio below the floor and
turns the check red. **Falsified if** the seeded invalidator goes undetected, or the
"savings" number cannot be recomputed from retained transcripts.

## 2. External positioning: what may ever be claimed publicly

"Publicly" = anything leaving this repo's working context: README result sections, blog
posts, benchmark numbers, badges, talks, social posts, comparisons with other tools.

### 2.1 Claimable vs never claimable (charter, 2026-07-07)

| May be claimed publicly | Never claimable |
|---|---|
| [VERIFIED <date>] results that pass the §2.2 reproduction bar, quoted WITH model ID, params, N, CI, and date | Anything labeled candidate/open/planned — including every milestone in this file today |
| The charter itself, honestly framed ("we pre-declared X before building") | [GENERAL] field knowledge dressed up as fableopus findings |
| Measured failures ("we tried X, it missed the bar" + decision-log link) | Single-run outcomes, eyeball verdicts, demo anecdotes |
| [API-DOC] facts, attributed to the docs with their cache date | Cross-model/tool comparisons without same-task, same-N, CI-bearing evidence |
| | Cost/price figures without their date |

### 2.2 The reproduction bar — must ALL hold before any public claim

- [ ] **Fresh-clone reproduction**: documented commands, starting from `git clone` of
      this repo on a clean machine, re-produce the claimed numbers within the claim's
      stated CI. (Procedure is candidate — components like `uv run pytest -q` and the
      bootstrap were executed in this container class on 2026-07-07 per
      `fableopus-build-and-env`; no end-to-end fresh-clone run has ever happened.)
- [ ] Every number carries: exact model ID, request params, N, CI, and run date.
- [ ] Reproduction was executed by someone/something other than the claim's author, and
      its output is pasted, not summarized (change-control rule N8 applied outward).
- [ ] Raw artifacts behind the claim (`runs/<id>/` transcripts, summaries, registry
      rows) are retained and referenced.
- [ ] Any dollar figure states its price date and points at `claude-agents-reference`
      for the price table used.

Nondeterminism caveat [GENERAL]: E3 results are sampled, so "reproduce" means the
re-measured rate falls inside the ORIGINAL claim's CI at the same N — not bit-identical
transcripts. Claims must be worded to survive that (state the interval, not just the
point estimate).

### 2.3 No-oversell rule and gating

- Public artifacts are repo changes and go through `fableopus-change-control` like
  everything else: the artifact text is at least `CC-DOCS` (every claim labeled — the
  label check is that gate's own rule), and any performance/reliability/cost number in
  it must trace to `CC-BEHAVIOR`-grade evidence (a `fableopus-validation-and-qa` §5
  registry row plus the runs behind it). A number with no registry row does not ship.
- The gate mechanics live in `fableopus-change-control` (single home). This section adds
  only the frontier-specific bar (§2.2) — if the two ever disagree, change-control wins
  and this file gets amended.
- Status vocabulary is binding in public text too: "candidate", "open", "verified on
  <date> at N=<n>". Forbidden framings: "solves", "guarantees", "state of the art",
  "production-proven" — until the words are backed by a §2.2-passing result, and even
  then quote the numbers instead of the adjectives.
- Flipping any F1–F5 status, or publishing a first external claim, is a `CC-CHARTER`
  amendment to this file (owner approval per `fableopus-change-control` §4).

## 3. When NOT to use this skill

| You actually need... | Go to |
|---|---|
| What to build next, phase gates, day-to-day campaign work | `fableopus-reliability-campaign` |
| Sample sizes, Wilson CIs, pass@k, A/B decision rules | `fableopus-evidence-and-methodology` |
| Evidence classes, threshold registry, golden certification | `fableopus-validation-and-qa` |
| Change classes, merge gates, skill amendment mechanics | `fableopus-change-control` |
| Claude API facts: model IDs, prices, caching mechanics | `claude-agents-reference` |
| Cost/token/transcript measurement scripts themselves | `fableopus-diagnostics-and-tooling` |
| Run artifacts and transcript schema | `fableopus-run-and-operate` |
| Triage of a live failure (cache miss, 429, tool loop) | `fableopus-debugging-playbook` |
| Recording a missed milestone or abandoned approach | `fableopus-decision-log` |
| Claim-label style and doc templates for the public artifact's prose | `fableopus-docs-and-writing` |

## Provenance and maintenance

Authored 2026-07-07 against an empty repo (zero commits) [VERIFIED 2026-07-07]. Executed
that day in this container (Python 3.11.15): `evalstats.py ci 16 20`, `compare 16 20 12
20`, `compare 17 20 11 20`, `passk 20 16 1`, and `table` (outputs quoted above);
`transcript_stats.py` and `cost_report.py` on a schema-conformant two-request cache
fixture (hit ratio 0.422, cost $0.054500, exit 0) and `--help` for both plus
`token_count.py`; `sha256sum` on a fixture file. NOT verified: every "candidate" step
(harness, canary, routing runs, live cache hits, fresh-clone reproduction — none exist);
all Gap paragraphs are [GENERAL] field observations; prices/cache mechanics are [API-DOC]
(cache date 2026-06-24) via `claude-agents-reference`. No frontier milestone has been
attempted.

One-line re-verification commands:

```bash
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py ci 16 20          # expect Wilson CI [0.584, 0.919]
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/transcript_stats.py --help      # exit 0; cache-ratio tooling alive
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/cost_report.py --help           # exit 0
python3 .claude/skills/fableopus-diagnostics-and-tooling/scripts/token_count.py --help           # exit 0
grep -n "candidate — open" .claude/skills/fableopus-quality-frontier/SKILL.md                    # expect 6 matches (5 index rows + this line); fewer means a status flipped — audit the CC-CHARTER trail
grep -rln "quality-frontier" .claude/skills --include=SKILL.md                                   # inbound-routing drift check: expect ≥4 files — this one plus fableopus-change-control, fableopus-docs-and-writing, fableopus-reliability-campaign (their When-NOT tables route public claims here); fewer = a routing row was lost
```

If a re-verification command disagrees with this file, if any F1–F5 milestone is hit or
missed, or if prices/model IDs drift past the [API-DOC] cache date, amend this file with
fresh [VERIFIED <date>] stamps via the `fableopus-change-control` §4 process.
