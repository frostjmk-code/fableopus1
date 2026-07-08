---
name: fableopus-docs-and-writing
description: >-
  Docs-of-record map, inline prose templates (README skeleton, ADR, decision-log entry), and
  house style for fableopus1. Load when: creating or rewriting README.md or anything under
  docs/; you need the ADR or decision-log entry template text; deciding which document of
  record must be updated for a given change class; checking claim-label style
  ([VERIFIED]/[API-DOC]/[GENERAL]) or the Korean-chat/English-artifacts language rule; or
  auditing docs for unlabeled claims. Do NOT load for writing code or tests (see
  fableopus-architecture-contract and fableopus-validation-and-qa), for DL numbering/status
  mechanics (fableopus-decision-log), for WHEN an ADR is required
  (fableopus-architecture-contract), or for merge gates (fableopus-change-control).
---

# fableopus docs and writing

Charter document (2026-07-07), not incident-derived — the repo has no history to derive style
from. As of authoring, the working tree contains only `.claude/`, `.git/`, and a transient
`.ruff_cache/`: **no README.md and no `docs/` directory exist yet**
[VERIFIED 2026-07-07 — `ls -A .`]. This skill tells you what those
documents will be, gives you their templates inline, and defines the prose rules every repo
artifact follows.

This skill is the single home for: the docs-of-record map (§1), the README skeleton (§2), the
ADR body template (§3), the house-style rules (§5), and the change→doc update table (§6). The
decision-log entry FORMAT is homed in `fableopus-decision-log`; §4 carries a convenience copy
that must match it exactly.

## 1. Map of records — what lives where

| Record | Location | Exists? (2026-07-07) | Format / protocol home | Changed via |
|---|---|---|---|---|
| Front door | `README.md` (repo root) | No [VERIFIED 2026-07-07] | Skeleton: §2 (here) | `CC-DOCS` gate, `fableopus-change-control` |
| Decision log (investigations, dead ends, reverts, threshold changes) | `docs/decisions/DL-NNN-<slug>.md` | No — seed per `fableopus-decision-log` §6 [VERIFIED 2026-07-07] | Format, numbering, status vocabulary: `fableopus-decision-log` | Usually `CC-DOCS`; inherits the class of a same-set code change |
| Architecture Decision Records (ADRs) | **Same directory**: `docs/decisions/DL-NNN-<slug>.md`, frontmatter `tags: [adr]` | No | WHEN required: `fableopus-architecture-contract` §5. Filing/numbering: `fableopus-decision-log` §2. Body template: §3 (here) | Rides with the change that triggered it (usually `CC-BEHAVIOR`/`CC-CHARTER`) |
| Operational knowledge for agents | `.claude/skills/<name>/SKILL.md` | Yes — 11 skills at authoring time, this one is #12 [VERIFIED 2026-07-07 — `ls .claude/skills/`] | Frontmatter + section conventions: §5 (here); amendment process: `fableopus-change-control` §4 | `CC-CHARTER` — never drive-by edited |

Rules that keep the map honest:

- **There is NO `docs/adr/` directory in this repo's convention.** ADRs share `docs/decisions/`
  and the single `DL-NNN` number sequence, tagged `adr` (charter decision homed in
  `fableopus-decision-log` §2 — one sequence prevents ID collisions). If you find any document
  referencing `docs/adr/`, treat it as a bug in that document and fix it to point here.
- This table is a directory of homes, not a second home. Never restate a homed fact here;
  update the pointer if a home moves (full amendment path, `fableopus-change-control` §4).
- Every record's "Exists?" column is dated. When you create a record, update the column with a
  fresh `[VERIFIED <date>]` in the same change set.

## 2. README skeleton (template — single home here)

`uv init --package` creates a stub `README.md` during bootstrap
[VERIFIED 2026-07-07 — bootstrap sequence executed in this container class; procedure home:
`fableopus-build-and-env`]. Replace the stub with this skeleton, filling the angle-bracket
slots. Keep the README a *front door*: it points at single homes, it does not duplicate them.
At most one short happy-path command block is allowed, each labeled with its home skill.

```markdown
# fableopus

A Claude-based AI agent application in Python. Project goal (owner interview, 2026-07-07):
product-grade reliability and operational excellence, not research novelty.

**Status (<date>):** <one honest line, e.g. "pre-implementation: charter skills only, no code">.
Update this line, with its date, whenever it stops being true.

## Quickstart

Environment recreation is homed in `.claude/skills/fableopus-build-and-env/` — read it before
deviating. Happy path:

    uv sync
    uv run pytest -q
    uv run fableopus --help

## Where things live

| Path | What it is |
|---|---|
| `src/fableopus/` | Application code (layer map: `.claude/skills/fableopus-architecture-contract/`) |
| `docs/decisions/` | Decision log + ADRs, one DL-NNN sequence |
| `.claude/skills/` | Operational runbooks for agents and humans |
| `runs/<run_id>/` | Per-run artifacts (transcripts, usage) — conventions in `fableopus-run-and-operate` |
| `evals/` | Eval harness tasks and scoring |

## Documents of record

Investigations and reverts → `docs/decisions/` (protocol: `fableopus-decision-log`).
Architecture decisions → same directory, tagged `adr` (triggers: `fableopus-architecture-contract`).
All changes gate through `fableopus-change-control`.

## For agents

Start at `.claude/skills/` — each skill's description says when to load it. Never merge
without loading `fableopus-change-control`.
```

Notes on the skeleton:

- The `Where things live` rows for `src/`, `runs/`, `evals/` describe the *intended* layout
  (charter, `fableopus-architecture-contract` §1) — none of those paths exist yet
  [VERIFIED 2026-07-07]. Delete or add rows as reality changes; keep the table matching `ls`.
- The three quickstart commands are the prescribed bootstrap happy path; `uv run pytest -q`
  was executed successfully in this container class on 2026-07-07 (`fableopus-build-and-env`
  is the home). `uv run fableopus --help` is a **candidate — verify before relying on**: no
  entrypoint exists yet.

## 3. ADR template (single home here)

ADR = Architecture Decision Record: a short document capturing one decision, its context,
alternatives, and consequences, so future readers know *why*. When an ADR is REQUIRED is homed
in `fableopus-architecture-contract` §5 (exhaustive trigger list). Filing location, `DL-NNN`
numbering, and the four-value status vocabulary are homed in `fableopus-decision-log` §2–3.
This section owns only the body template.

The frontmatter is **identical** to a decision-log entry (plus the `adr` tag), so every
maintenance command in `fableopus-decision-log` §8 parses ADRs unchanged
[VERIFIED 2026-07-07 — the §8 index, status-audit, and an `adr`-tag filter were run against a
mock `docs/decisions/` containing one DL entry and one ADR built from this template; all
parsed correctly]. The body sections differ from a DL entry — an ADR records a *choice*, not
an *investigation*:

```markdown
---
id: DL-NNN
title: <decision-first one-liner, e.g. "Adopt RunConfig overlay for per-run overrides">
date: <ISO date>
status: open
tags: [adr]
---

## Context
(What forced a decision: the invariant at risk, the tripped "revisit when..." condition, or
the new requirement. Cite the fableopus-architecture-contract section by number.)

## Decision
(One or two sentences, active voice: "We will ...")

## Alternatives considered
(Each alternative plus the concrete reason it lost. "None considered" is a red flag.)

## Consequences
(What becomes easier, what becomes harder, and which invariants, docs, and skills must be
updated in the SAME change set.)

## Evidence
(Commands run + output, eval numbers, or labeled [API-DOC]/[GENERAL] reasoning. Same evidence
bar as fableopus-decision-log §5.)

## References
(Sibling DL entries, skills touched — by skill name in backticks — and PRs/commits.)
```

Status mapping (keeps ONE status vocabulary — the decision-log's — instead of inventing
"proposed/accepted"): ADR under discussion = `open`; adopted = `resolved`; rejected =
`wontfix`; overturned by a later ADR = `superseded-by: DL-NNN`. Never edit an adopted ADR's
Decision — write a superseding one (`fableopus-decision-log` §2 immutability rule).

## 4. Decision-log entry template (convenience copy — format home: `fableopus-decision-log`)

Reproduced verbatim from `fableopus-decision-log` §4 so you can grab both templates from one
place. **On any divergence, `fableopus-decision-log` wins and this copy must be fixed in the
same change set.** Numbering command, slug command, and scaffold heredoc live there; the
required content per section and the evidence bar are its §3 and §5.

```markdown
---
id: DL-NNN
title: <symptom-first one-liner>
date: <ISO date>
status: open
tags: []
---

## Symptom
(observable behavior, verbatim error strings)

## Investigation
(what was tried, in order, including dead ends)

## Root cause
(one sentence; "Unknown as of <date>" is acceptable while status is open)

## Evidence
(commands run + observed output, copy-pasted)

## Decision / outcome
(fix adopted, approach rejected, revert, threshold change)

## References
(commits, PRs, sibling DL entries, skills)
```

## 5. House style

All rules are charter decisions (2026-07-07). The claim-label rule is enforced as
non-negotiable N2 in `fableopus-change-control`; everything else here is style, amendable via
the full path in that skill.

| # | Rule | Detail |
|---|---|---|
| S1 | **Repo artifacts in English.** | Code, comments, docstrings, README, `docs/**`, skills, commit messages, PR descriptions: English. Charter assumption (2026-07-07). |
| S2 | **Chat with the owner in Korean.** | Interactive conversation with the repo owner is conducted in Korean. Charter assumption (2026-07-07): the owner communicates in Korean. This governs chat only — artifacts stay English per S1. If the owner switches language or asks otherwise, follow the owner and amend this row (full path, `fableopus-change-control` §4). |
| S3 | **Imperative runbook voice for skills.** | "Run X. If you see Y, do Z." No passive voice, no "one might consider". Audience: a zero-context mid-level engineer or Sonnet-class model. |
| S4 | **Every factual claim labeled.** | `[VERIFIED <date>]` (executed here), `[API-DOC]` (official Claude API docs — the facts themselves are homed in `claude-agents-reference`), or `[GENERAL]` (engineering knowledge, never dressed up as project experience). Rule home: `fableopus-change-control` N2. |
| S5 | **Volatile facts carry dates.** | Versions, prices, model IDs, "exists/does not exist" statements: always dated. An undated volatile fact is a future lie. |
| S6 | **Never invent history.** | Rules adopted before evidence exists are written as "Charter rule (2026-07-07), not incident-derived". No fabricated incidents, benchmarks, or lessons (`fableopus-change-control` N5). |
| S7 | **Tables and checklists over prose.** | Define every jargon term once at first use. Commands in fenced blocks, copy-pasteable, from a stated working directory. |
| S8 | **Cross-reference by skill name.** | Sibling skills in backticks (`fableopus-build-and-env`), never by absolute path as a load-bearing reference. One home per fact class (`fableopus-change-control` N6). |
| S9 | **Skill file shape.** | YAML frontmatter (`name`, trigger-rich `description` that also says when NOT to load), a "When NOT to use this skill" table, and a closing "Provenance and maintenance" section with one-line re-verification commands. |

Label usage examples (S4):

| Label | Use when | Example |
|---|---|---|
| `[VERIFIED 2026-07-07]` | You ran the command in this container and saw the output | "`uv run pytest -q` → 1 passed [VERIFIED 2026-07-07]" |
| `[API-DOC]` | Fact from the official Claude API docs pack (cache date 2026-06-24) | "Cache reads cost ≈0.1× input price [API-DOC 2026-06-24]" |
| `[GENERAL]` | General engineering knowledge, no project evidence | "Duplicated facts drift independently [GENERAL]" |

Audit commands, run from the repo root [VERIFIED 2026-07-07 — executed against the
11 existing skill files and against a planted unlabeled file, which was correctly flagged]:

```bash
# Labels per skill file (a 0 or a missing file means trouble):
grep -rcE '\[(VERIFIED [0-9]{4}-[0-9]{2}-[0-9]{2}|API-DOC|GENERAL)' .claude/skills/*/SKILL.md

# Files with ZERO labels — no output means every file carries at least one label:
grep -rLE '\[(VERIFIED [0-9]{4}-[0-9]{2}-[0-9]{2}|API-DOC|GENERAL)' .claude/skills/*/SKILL.md docs/ 2>/dev/null
```

A freshly scaffolded DL/ADR entry legitimately shows zero labels until Evidence is filled —
that is the audit telling you Evidence is still empty, not a false positive.

## 6. Update rules — which document gets updated when

Change classes (`CC-*`) are homed in `fableopus-change-control` §1; this table maps events to
the documents of record that must be updated **in the same change set** (a stale doc of record
is worse than none — same principle as `fableopus-architecture-contract` §5 step 4). Charter
table (2026-07-07).

| Event | Typical class | Update in the same change set |
|---|---|---|
| Bootstrap lands (first `pyproject.toml`) | `CC-INFRA` | Replace the `uv init` README stub with the §2 skeleton; date the Status line |
| New top-level directory or module layer | `CC-CODE`+ | README "Where things live" row; ADR if it trips an `fableopus-architecture-contract` §5 trigger |
| Prompt, model ID, tool definition, or param change | `CC-BEHAVIOR` | Eval evidence per gate; ADR only if a design decision changed |
| Eval threshold change | `CC-BEHAVIOR` | DL entry BEFORE merge (`fableopus-decision-log` T4) |
| Revert or abandoned approach | inherits | DL entry in the same change set (T2/T3) |
| Investigation > 30 min, any outcome | usually `CC-DOCS` | DL entry (T1) |
| Architecture decision (layer move, invariant change, wrapper bypass) | `CC-BEHAVIOR`/`CC-CHARTER` | ADR (§3 template) filed in `docs/decisions/`; update the affected `fableopus-architecture-contract` section |
| New/changed config setting | `CC-CODE`/`CC-BEHAVIOR` | `fableopus-config-and-flags` catalog via its add-a-setting checklist |
| New dependency or version bump | `CC-INFRA` (request-path deps: `CC-BEHAVIOR`) | Lockfile diff explained per gate; `fableopus-build-and-env` if the bootstrap procedure changes |
| CLI/entrypoint change | `CC-CODE`+ | README Quickstart block; `fableopus-run-and-operate` |
| Skill content change | `CC-CHARTER` | Amendment per `fableopus-change-control` §4; DL entry for scope changes; refresh that skill's Provenance |
| Repo status change (code exists, CI added, first release) | varies | README Status line with a fresh date; the "Exists?" column in §1 |

Tie-breaker: if an event matches multiple rows, do the union of the right-hand cells. If no
row matches and the change is user-visible, update the README at minimum — the front door must
never describe a repo that no longer exists.

## When NOT to use this skill

| If you need... | Go to |
|---|---|
| Writing code or tests (this skill covers neither) | `fableopus-architecture-contract` (design), `fableopus-validation-and-qa` (tests/evidence) |
| DL numbering, next-ID command, status vocabulary, evidence bar, seeding DL-001 | `fableopus-decision-log` |
| Whether a change REQUIRES an ADR | `fableopus-architecture-contract` §5 |
| Change classification, gates, merge rules, skill amendment process | `fableopus-change-control` |
| Claude API facts, model IDs, pricing | `claude-agents-reference` |
| Writing any public-facing claim or result number (README result section, benchmark, badge, talk) — what may ever be claimed, and the reproduction bar | `fableopus-quality-frontier` |
| Environment bootstrap, uv, dependencies, API keys | `fableopus-build-and-env` |
| Running the app, run-artifact and logging conventions | `fableopus-run-and-operate` |
| Measuring cost/tokens/transcripts | `fableopus-diagnostics-and-tooling` |

## Provenance and maintenance

Authored 2026-07-07 as a charter document against a repo with no README, no `docs/`, and 11
existing skills. What was verified, and how:

- Repo state: `ls -A .` → `.claude`, `.git`, `.ruff_cache` only; explicit
  `ls` of `README.md` and `docs/` both "No such file or directory" [VERIFIED 2026-07-07].
- Template compatibility: a mock `docs/decisions/` was built in the scratchpad with one DL
  entry (§4 template) and one ADR (§3 template); the `fableopus-decision-log` §8 index command,
  status audit, and `grep -l '^tags:.*adr'` filter all parsed both files correctly
  [VERIFIED 2026-07-07].
- Label-audit greps (§5): executed against all 11 existing `SKILL.md` files (counts 15–83
  labels each, none unlabeled) and against a planted unlabeled file, which was flagged
  [VERIFIED 2026-07-07].
- Bootstrap facts referenced in §2 (README stub from `uv init --package`, `uv run pytest -q`
  green) come from the bootstrap sequence executed in this container class on 2026-07-07;
  procedure home `fableopus-build-and-env` [VERIFIED 2026-07-07].
- NOT verified: the Korean/English language rule is a **charter assumption** (2026-07-07,
  owner communicates in Korean), not a confirmed standing preference; `uv run fableopus --help`
  is a candidate command (no entrypoint exists); the §6 event→doc table is untested against
  real change volume [GENERAL]. Amend any of these via `fableopus-change-control` §4.

Re-verification one-liners (run from the repo root; no git required):

```bash
ls -A .                                   # charter baseline 2026-07-07: .claude .git .ruff_cache only
test -f README.md && echo "README exists - check it matches section 2" || echo "README missing - seed from section 2 after bootstrap"
ls docs/decisions/ 2>/dev/null || echo "decision log not seeded - see fableopus-decision-log section 6"
grep -l '^tags:.*adr' docs/decisions/DL-*.md 2>/dev/null      # lists ADRs; silence = none filed yet
grep -rLE '\[(VERIFIED [0-9]{4}-[0-9]{2}-[0-9]{2}|API-DOC|GENERAL)' .claude/skills/*/SKILL.md   # no output = every skill carries labels
```

If any result differs from the claims above, refresh the affected line with a new date via the
`fableopus-change-control` §4 fast path — or the full path if a rule's meaning changes.
