---
name: fableopus-decision-log
description: >-
  The failure-archaeology protocol: how every investigation, dead end, revert, rejected fix, and
  eval-threshold change gets recorded as a numbered file in docs/decisions/DL-NNN-<slug>.md so no
  battle is re-fought. Load when: you just spent more than 30 minutes investigating anything; you
  are about to revert or abandon an approach; you changed an eval acceptance threshold; you need
  the next DL number, the entry template, or the status vocabulary (open/resolved/wontfix/
  superseded-by); or before starting ANY debugging session, to check whether the battle was
  already fought. Do NOT load for live triage of a failure in progress (that is
  fableopus-debugging-playbook), for merge gates and change classification
  (fableopus-change-control), or for ADR/README prose templates (fableopus-docs-and-writing).
---

# Decision log: the failure-archaeology protocol

Charter document (2026-07-07). This protocol was NOT derived from past incidents — the repo has
exactly one recorded event (DL-001, §6: the discovery that the repo is empty). Every rule below is
an initial charter decision. The `docs/decisions/` directory **does not exist yet**
[VERIFIED 2026-07-07 — no `docs/` in the working tree; only `.claude/`, `.git/`, and transient
tool caches (`.ruff_cache/`) exist]; §6 tells you how to seed it.

**Why this exists:** an agent session has no memory of previous sessions. Without written
archaeology, every future session risks re-running the same failed investigation, re-trying the
same rejected fix, or re-reverting the same "improvement". The decision log is the single home for
raw investigation records; `fableopus-debugging-playbook` is the distilled symptom→triage index
built on top of it (§7).

## 0. Prime directive — search before you dig

Before starting any investigation, check whether it was already fought:

```bash
cd "$(git rev-parse --show-toplevel)"
grep -ril "<distinctive error string or symptom keyword>" docs/decisions/ 2>/dev/null
```

If a hit's status is `resolved` or `wontfix`, read it before doing anything else. If `open`,
continue that entry instead of opening a new one. If the directory does not exist, you are the
first — proceed, and expect to create it (§2).

## 1. Triggers — events that REQUIRE an entry

Charter rules (2026-07-07), not incident-derived. "MUST" means the change-control gates treat a
missing entry as a blocker (see `fableopus-change-control`, non-negotiable N5: no claimed lesson
without a record behind it).

| # | Event | Entry required? | Typical initial status |
|---|-------|-----------------|------------------------|
| T1 | Any investigation exceeding **30 minutes wall clock**, regardless of outcome | MUST | `open` (or `resolved` if closed same session) |
| T2 | Any **revert** of a merged change | MUST, in the same change set as the revert | `resolved` (the revert is the outcome) |
| T3 | Any **rejected approach or fix** — you tried it, it did not survive | MUST | `wontfix` or `resolved` with the rejection as outcome |
| T4 | Any **eval acceptance-threshold change** (raising or lowering) | MUST, before the threshold change merges (see `fableopus-validation-and-qa`) | `resolved` |
| T5 | Amending a non-negotiable or gate in `fableopus-change-control` (old rule → new rule → why) | MUST, same change set | `resolved` |
| T6 | Filing an ADR (Architecture Decision Record — see `fableopus-architecture-contract` for when, `fableopus-docs-and-writing` for the template) | MUST — ADRs live in this directory and numbering (§2) | `resolved` |
| T7 | Promoting a lesson into a `fableopus-debugging-playbook` row | MUST cite an existing DL entry (§7) | n/a (cites an entry) |
| T8 | Dead end under 30 minutes with no artifacts touched | SHOULD if the dead end is non-obvious; otherwise skip | `wontfix` |

If in doubt, write the entry. A redundant record costs five minutes; a re-fought battle costs a
session. [GENERAL]

## 2. Storage convention

Charter (2026-07-07). Single home for record location and numbering — sibling skills reference
this section instead of restating it.

| Rule | Value |
|------|-------|
| Location | `docs/decisions/DL-NNN-<slug>.md`, in-repo, committed like code |
| Directory status | Does not exist yet [VERIFIED 2026-07-07]. First entry creates it: `mkdir -p docs/decisions` |
| Numbering | `DL-` + zero-padded 3 digits (`DL-001`, `DL-002`, ...). One monotonically increasing sequence. Never reuse, never renumber, never leave gaps deliberately |
| ADRs | Share the same directory and the same `DL-NNN` sequence, tagged `adr` in frontmatter — one sequence prevents ID collisions between record kinds |
| Slug | Lowercase `a-z0-9` and hyphens, 3–8 words, derived from the title |
| Immutability | Entries are append-mostly: fix typos freely, but never rewrite Symptom/Evidence after the fact. To change a conclusion, add a new entry and mark the old one `superseded-by: DL-NNN` |
| Change class | Adding/editing an entry is a docs-class change under `fableopus-change-control` — unless it lands in the same change set as code (revert, threshold change), in which case it inherits that change's class |

Compute the next free ID (returns `DL-001` when the directory is empty or missing)
[VERIFIED 2026-07-07 — tested against a mock directory with entries 001/002/009 → `DL-010`, and
against an empty directory → `DL-001`]:

```bash
cd "$(git rev-parse --show-toplevel)"
printf 'DL-%03d\n' $(( $(ls docs/decisions/DL-*.md 2>/dev/null | sed -E 's/.*DL-([0-9]+).*/\1/' | sort -n | tail -1 | sed 's/^0*//') + 1 ))
```

Generate a slug from a title [VERIFIED 2026-07-07 — `"Cache misses after prompt reorder!"` →
`cache-misses-after-prompt-reorder`]:

```bash
echo "Cache misses after prompt reorder!" | tr '[:upper:]' '[:lower:]' | tr -cs 'a-z0-9' '-' | sed 's/^-//;s/-$//'
```

## 3. Record format

Every entry is one Markdown file: YAML frontmatter (machine-greppable) + fixed body sections.

**Frontmatter fields (all required except `tags` and `superseded-by`):**

| Field | Content |
|-------|---------|
| `id` | `DL-NNN`, must match the filename |
| `title` | One line, symptom-first, greppable ("Cache misses after prompt reorder", not "Caching issue") |
| `date` | ISO date the investigation started |
| `status` | One of the four values below |
| `tags` | Optional list: e.g. `[caching]`, `[revert]`, `[eval-threshold]`, `[adr]` |
| `superseded-by` | Required iff status is `superseded-by`: the replacing entry's ID |

**Status vocabulary (exactly these four):**

| Status | Meaning | Terminal? |
|--------|---------|-----------|
| `open` | Investigation in progress or parked; root cause may be `unknown` | No — revisit or close |
| `resolved` | Root cause found and outcome adopted (fix, revert, threshold change, ADR accepted) | Yes |
| `wontfix` | Understood well enough, deliberately not pursuing; entry records WHY not | Yes |
| `superseded-by` | A later entry (`superseded-by: DL-NNN`) replaces this conclusion | Yes |

**Body sections, in this order:**

| Section | Must contain |
|---------|--------------|
| `## Symptom` | Observable behavior only — verbatim error strings, exit codes, wrong numbers. No interpretation |
| `## Investigation` | What was tried, in order, INCLUDING dead ends — dead ends are the payload of this protocol |
| `## Root cause` | One or two sentences. `Unknown as of <date>` is honest and acceptable while `open` |
| `## Evidence` | Commands run + observed output, copy-pasted (see §5 for the bar) |
| `## Decision / outcome` | What was adopted or rejected, and the consequence for the repo |
| `## References` | Commits/PRs, sibling DL entries, skills touched (by skill name, in backticks) |

## 4. How to write an entry — runbook

1. Run the §0 search. Duplicate battle → read it, stop or continue the existing entry.
2. Compute `ID` (§2 command) and `SLUG` (§2 command).
3. Create the scaffold — the following exact sequence was executed successfully
   [VERIFIED 2026-07-07, in a scratch directory]:

```bash
cd "$(git rev-parse --show-toplevel)"
ID=DL-002   # from the §2 command
SLUG=your-slug-here
mkdir -p docs/decisions
cat > "docs/decisions/${ID}-${SLUG}.md" <<'EOF'
---
id: DL-002
title: <symptom-first one-liner>
date: 2026-07-07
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
EOF
```

4. Fill Symptom and Evidence FIRST, while the terminal output still exists. Investigation and
   Root cause can wait; evidence cannot be reconstructed later. [GENERAL]
5. Before setting a terminal status, run the §5 checklist.
6. If the entry closes an incident that should become reusable triage knowledge, follow §7.

## 5. Evidence bar — what counts

An entry with an empty or hand-waved Evidence section is not a record, it is an opinion. Checklist
before closing:

- [ ] Every claim in Evidence is a command plus its observed output, pasted — not paraphrased from
      memory.
- [ ] Claims are labeled `[VERIFIED <date>]` (executed here), `[API-DOC]` (official Claude API
      docs — numbers themselves live in `claude-agents-reference`), or `[GENERAL]` (engineering
      knowledge, not project experience).
- [ ] For API failures: the HTTP status, exception class, and `response._request_id` are captured
      (the capture snippet is in `fableopus-debugging-playbook`, "first 60 seconds").
- [ ] Volatile facts (versions, model IDs, prices) carry their date.
- [ ] Nothing is presented as project history unless a DL entry or repo evidence backs it
      (`fableopus-change-control` N5).
- [ ] Root cause is falsifiable — a reader could re-run the Evidence commands and disagree.

## 6. DL-001 — the seed entry (the only real event so far)

When you create `docs/decisions/` for the first time, copy the block below **verbatim** into
`docs/decisions/DL-001-empty-repo-discovery.md` before adding your own entry. Until then, this
inline copy IS the record.

```markdown
---
id: DL-001
title: Repository discovered completely empty at project start
date: 2026-07-07
status: resolved
tags: [greenfield, charter]
---

## Symptom
The repository frostjmk-code/fableopus1, expected to
contain a project, contains no commits, no files, no CI, and no issues.

## Investigation
Discovery session of 2026-07-07 checked local git state, the remote, and GitHub metadata before
concluding the repo was truly empty rather than mis-cloned.

## Root cause
Brand-new repository: created 2026-07-07T09:03Z, nothing ever committed or pushed. Not an error.

## Evidence
Captured in the discovery session, 2026-07-07 [VERIFIED 2026-07-07]:
- `git log --all` — no output (zero commits on any ref).
- `git ls-remote origin` — no output (zero refs on the remote).
- GitHub API repo metadata: size=0, created_at 2026-07-07T09:03Z.

## Decision / outcome
1. The planned skill taxonomy was adapted for a greenfield repo: history-based skills
   ("lessons learned", incident postmortems) were converted into charter PROTOCOLS that define
   how history will be recorded, instead of pretending history exists.
2. Owner interview (2026-07-07) captured the founding decisions: project is a Claude-based
   AI-agent application; primary language Python; primary audience of the skills is Claude
   agents doing automated development here; "beyond state of the art" means product quality —
   reliability and operational excellence, not research novelty.
3. Consequence for all skills: every rule is labeled a charter decision; inventing incidents,
   benchmarks, or lessons is prohibited (fableopus-change-control, non-negotiable N5).

## References
`fableopus-change-control` (N5, gates), `fableopus-decision-log` (this protocol),
the 14-skill library under .claude/skills/.
```

Seeding commands (repeat of §4 mechanics with this content; `mkdir -p` verified
[VERIFIED 2026-07-07]):

```bash
cd "$(git rev-parse --show-toplevel)"
mkdir -p docs/decisions
# then paste the block above into docs/decisions/DL-001-empty-repo-discovery.md
```

## 7. Feeding the debugging playbook

Division of labor (charter): the decision log is the **raw archive** (complete, chronological,
never edited after the fact); `fableopus-debugging-playbook` is the **distilled index**
(symptom→triage rows, deduplicated, kept current). Entries flow one way, log → playbook:

1. Close the DL entry (`resolved` or `wontfix`) with the §5 evidence bar met.
2. If the lesson generalizes (the same symptom could recur), add or amend a playbook row. The row
   MUST cite the entry by ID — e.g. a `DL refs` note such as `DL-007` — so a reader can descend
   from the one-line triage to the full evidence.
3. Route the playbook edit through `fableopus-change-control` (skills amendments follow its
   procedure; per T5, an entry documenting the rule change may itself be required).
4. Never edit a playbook row's claim without a DL entry behind it — a playbook row with no DL
   citation is [API-DOC]/[GENERAL] seed content, not project experience, and must stay labeled
   as such.

Superseding: if a later investigation overturns a playbook row's source entry, write the new
entry, set the old one's status to `superseded-by`, and update the row's citation in the same
change set.

## 8. Maintenance commands

All verified against a mock `docs/decisions/` containing four entries [VERIFIED 2026-07-07].
Run from the repo root.

One-line index (id | status | title):

```bash
for f in docs/decisions/DL-*.md; do awk -F': ' '/^id:/{id=$2} /^title:/{t=$2} /^status:/{s=$2} END{printf "%s | %-9s | %s\n", id, s, t}' "$f"; done
```

Status audit (every entry's status, for spotting stale `open` items):

```bash
grep -H '^status:' docs/decisions/DL-*.md
```

Open entries only:

```bash
grep -l '^status: open' docs/decisions/DL-*.md
```

Review cadence (charter, candidate — adjust once real load is known): scan the open-entries list
at the start of any session that plans to debug or refactor; an `open` entry older than 30 days
should be closed as `wontfix` (with reason) or explicitly re-parked with a dated note.

## When NOT to use this skill

| If you need... | Go to |
|----------------|-------|
| Live triage of an ongoing failure (API errors, tool loops, cache misses) | `fableopus-debugging-playbook` |
| Merge gates, change classification, amending skills or non-negotiables | `fableopus-change-control` |
| When an ADR is required + what it must cover | `fableopus-architecture-contract` |
| ADR/README/entry prose templates and house style | `fableopus-docs-and-writing` |
| Test evidence standards, eval thresholds themselves | `fableopus-validation-and-qa` |
| Statistics for nondeterministic evals (whether a threshold change is justified) | `fableopus-evidence-and-methodology` |
| Claude API facts, model IDs, pricing | `claude-agents-reference` |
| Environment/bootstrap problems (uv, imports, keys) | `fableopus-build-and-env` |

## Provenance and maintenance

Authored 2026-07-07 as a charter protocol; the repo had one recordable event (DL-001) and zero
incident history. Sources: repo state inspected in this container [VERIFIED 2026-07-07]; DL-001
evidence (git log/ls-remote outputs, GitHub API size=0 and created_at 2026-07-07T09:03Z) captured
in the discovery session of 2026-07-07 and carried forward here — the GitHub API call requires
authenticated access and was not re-runnable in the authoring container. Shell commands in §2, §4,
and §8 were executed against a mock `docs/decisions/` directory (populated and empty cases) in a
scratch directory on 2026-07-07. The 30-minute trigger, 30-day staleness cadence, and
one-sequence-for-ADRs rule are charter choices [GENERAL], open to amendment via
`fableopus-change-control` (which requires a DL entry for the amendment — T5).

Re-verification one-liners:

```bash
ls docs/decisions/ 2>/dev/null || echo "directory still missing - seed DL-001 per section 6"
test -f docs/decisions/DL-001-empty-repo-discovery.md && echo "DL-001 seeded" || echo "DL-001 not yet seeded"
cd "$(git rev-parse --show-toplevel)" && printf 'next: DL-%03d\n' $(( $(ls docs/decisions/DL-*.md 2>/dev/null | sed -E 's/.*DL-([0-9]+).*/\1/' | sort -n | tail -1 | sed 's/^0*//') + 1 ))
git log --all --oneline | head -3   # re-check repo history claims (run manually; discovery-session evidence for DL-001)
```
