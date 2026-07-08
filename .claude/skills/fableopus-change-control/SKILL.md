---
name: fableopus-change-control
description: >-
  Load BEFORE merging, committing, or approving ANY change in this repo, and whenever you must
  classify a diff (docs-only? behavior-affecting?), decide what evidence/review a change needs,
  edit anything that alters LLM behavior (prompts, model IDs, thinking/effort params, tool
  definitions, eval thresholds), or amend a skill under .claude/skills/. Also load when asked
  "does this need evals/review?" or "can I just push this?". Do NOT load for how to actually run
  tests/evals (see fableopus-validation-and-qa), Claude API facts (see claude-agents-reference),
  environment bootstrap (see fableopus-build-and-env), or ADR mechanics (see
  fableopus-architecture-contract).
---

# fableopus-change-control

This skill is the **single home** for change classification, per-class gates, review/merge rules,
the non-negotiables charter, and the skill amendment process in `frostjmk-code/fableopus1`.
Other skills reference these rules by pointing here; if another document appears to state a
different gating rule, this skill wins and the other document must be fixed.

Context that shapes everything below: this repo was empty at charter time (created
2026-07-07T09:03Z, zero commits) [VERIFIED 2026-07-07 via `git log --all` and
`git ls-remote origin` during repo discovery]. Every rule in this file is therefore an **initial
charter decision, not incident-derived**. There are no "lessons learned" yet — do not invent any.

## When NOT to use this skill

| You actually need... | Go to |
|---|---|
| How to run pytest/evals, what counts as evidence, thresholds | `fableopus-validation-and-qa` |
| Claude API parameters, model IDs, pricing, agent-loop patterns | `claude-agents-reference` |
| Recreating the dev environment, uv bootstrap, dependency policy | `fableopus-build-and-env` |
| Writing/updating an ADR, architecture invariants | `fableopus-architecture-contract` |
| Recording a decision or investigation (format, location) | `fableopus-decision-log` |
| Doc templates and house style | `fableopus-docs-and-writing` |
| Writing any public-facing claim or result number (README result, benchmark, badge, talk) — the binding public-claims policy and reproduction bar | `fableopus-quality-frontier` |
| Debugging a failure (not gating a change) | `fableopus-debugging-playbook` |

## 1. Change classes

Classify every diff into exactly one class **before** doing the work, using the file list of the
diff (standard git usage: `git diff --name-only <base>...HEAD` [GENERAL]). If a diff spans
multiple classes, gate the whole diff at the **strictest** class touched (see ordering below).

| Class | ID | Definition | Examples |
|---|---|---|---|
| Docs-only | `CC-DOCS` | Touches only prose artifacts with no runtime or tooling effect | `README.md`, `docs/**` prose, comments-only edits |
| Code, no behavior change | `CC-CODE` | Source changes intended to preserve observable behavior | Refactors, renames, type annotations, lint fixes, dead-code removal |
| Behavior-affecting | `CC-BEHAVIOR` | ANY change that can alter what the agent/LLM does or how it is judged | Prompt text (system or templates), model ID, `thinking`/`output_config.effort`/`max_tokens`, tool definitions (names, schemas, descriptions), retry/timeout policy, cache breakpoint placement, eval thresholds or eval datasets |
| Infra / CI | `CC-INFRA` | Build, dependency, CI, or environment plumbing | `pyproject.toml`, `uv.lock`, CI workflows, `.env.example`, proxy config |
| Skill / charter amendment | `CC-CHARTER` | Edits under `.claude/skills/**` or to any charter rule in §3 | Amending a skill, adding a skill, changing a gate in this file |

Strictness ordering (loosest → strictest): `CC-DOCS` < `CC-CODE` < `CC-INFRA` < `CC-BEHAVIOR` < `CC-CHARTER`.

**Boundary rulings** (charter decisions, 2026-07-07, not incident-derived):

- Prompt wording lives in code strings, but a "wording tweak" to any prompt is `CC-BEHAVIOR`,
  never `CC-DOCS` or `CC-CODE`. Prompts are behavior. [GENERAL rationale: small prompt edits
  measurably shift LLM outputs.]
- Upgrading the `anthropic` SDK or any dependency on the request path is `CC-BEHAVIOR`
  (gate as behavior), even though the diff is only `pyproject.toml`/`uv.lock`. Other dependency
  changes are `CC-INFRA`.
- Changing an eval threshold is `CC-BEHAVIOR`: it changes what the repo accepts as working,
  which is a behavior claim. Threshold discipline itself lives in `fableopus-validation-and-qa`.
- A comments-only edit inside a `.py` file is `CC-DOCS` — unless the "comment" is inside a
  prompt string or a tool `description` field the model sees, which makes it `CC-BEHAVIOR`.
- If you cannot decide between two classes, take the stricter one. Undecidable = stricter.

## 2. Gate table

Gates below name commands that are prescribed for this repo once the bootstrap from
`fableopus-build-and-env` lands; the repo has no application code yet [VERIFIED 2026-07-07:
at the discovery snapshot the root contained only `.git`; the `.claude/` skill tree was
added during skill authoring that same day]. The commands themselves were executed
successfully in this container class on 2026-07-07 (see Provenance).

| Class | Required evidence | Required checks (run all, paste output) | Review |
|---|---|---|---|
| `CC-DOCS` | Claim labels present on any new claim (§3 rule N2) | Secrets scan (below); render/read the doc once | Self-review OK |
| `CC-CODE` | Statement in the PR/commit body: "no intended behavior change" + why you believe it | `uv run ruff check .` and `uv run pytest -q` both green [VERIFIED 2026-07-07]; secrets scan | Self-review OK; second reviewer if the diff touches the agent loop or client wrapper |
| `CC-INFRA` | Lockfile diff explained; note which tools/versions changed | `uv run ruff check .`, `uv run pytest -q`, secrets scan; fresh-checkout bootstrap per `fableopus-build-and-env` if `pyproject.toml` changed | One reviewer (human or a separate agent session) |
| `CC-BEHAVIOR` | **Eval evidence per `fableopus-validation-and-qa`**: before/after numbers on the relevant eval set, sample size and method stated (statistics discipline: `fableopus-evidence-and-methodology`) | All `CC-INFRA` checks, plus the eval run(s); if a design decision changed, ADR per `fableopus-architecture-contract` | One reviewer, who must see the eval numbers, not a summary of them |
| `CC-CHARTER` | Amendment record per §4, including the single-home check | Secrets scan; re-run the Provenance commands of every skill file touched | Owner (repo owner) approval required |

Secrets scan — run from the repo root before every commit, any class
[VERIFIED 2026-07-07: matched a planted key, exit 1 on clean tree]:

```bash
grep -rnE 'sk-ant-[A-Za-z0-9_-]{16,}' --exclude-dir=.git --exclude-dir=.venv .
# Expected: no output, exit code 1. ANY match = stop, remove the secret, rotate the key.
```

Gate procedure (checklist):

- [ ] Classify the diff (§1). Mixed diff → strictest class.
- [ ] Run the required checks for that class; capture real output (no "should pass").
- [ ] Attach the required evidence to the PR/commit description with claim labels (§3, N2).
- [ ] Get the required review. "Reviewer" may be a separate Claude session with fresh context,
      except `CC-CHARTER`, which needs the owner.
- [ ] Only then merge. If any check fails, the change does not merge — no "fix forward on main".

## 3. Non-negotiables charter

Every rule here is a **Charter rule (2026-07-07), not incident-derived** — adopted at project
start because this repo had no history to learn from [VERIFIED 2026-07-07: empty repo]. Each
rule states its RATIONALE so future amenders can judge whether the rationale still holds.

| # | Rule | Rationale |
|---|---|---|
| N1 | Behavior-affecting changes require eval evidence per `fableopus-validation-and-qa`. No prompt/param/tool-definition change merges on vibes or a single transcript. | LLM outputs are nondeterministic; one good transcript is not evidence [GENERAL]. The project goal is product reliability, which only measurements can establish. |
| N2 | No runbook claim without a verification label: every factual claim in skills/docs carries `[VERIFIED <date>]`, `[API-DOC]`, or `[GENERAL]`. Volatile facts (versions, prices, model IDs) carry a date. | Unlabeled claims decay into folklore; downstream agents cannot distinguish tested facts from guesses, so they re-verify everything or trust nothing. |
| N3 | Secrets are never committed. API keys enter only via environment (`ANTHROPIC_API_KEY`, per `fableopus-build-and-env`); `.env` stays gitignored; the §2 secrets scan runs before every commit. A leaked key is rotated immediately, not just deleted from the diff. | Git history is effectively permanent; deleting a committed key does not un-leak it [GENERAL]. |
| N4 | Skills under `.claude/skills/**` are amended only via the §4 process. No drive-by edits, even "obvious" ones. | Skills are the repo's operating memory for agents; silent edits break the single-home map and can quietly change gates that other work relies on. |
| N5 | Never invent project history. No claimed incident, benchmark, or "lesson learned" without a decision-log record (`fableopus-decision-log`) or repo evidence behind it. | The repo started empty; fabricated history would be laundered into future decisions as if it were evidence. |
| N6 | Single-home rule: each fact class lives in exactly one skill; every other skill cross-references by skill name. Gating rules live here. | Duplicated facts drift independently; the copy someone reads is eventually the wrong one [GENERAL]. |
| N7 | Mixed diffs gate at the strictest class touched; undecidable classification defaults to the stricter class. | Class-shopping (splitting or mislabeling a diff to dodge a gate) is cheaper than the gate itself unless the default resists it. |
| N8 | Checks are pasted, not asserted. Gate evidence is actual command output / eval numbers, never "tests pass" prose. | Asserted-but-unrun checks are the failure mode this charter exists to prevent; output is cheap to paste and hard to fake honestly. |

Amending, adding, or removing any N-rule is itself a `CC-CHARTER` change (owner approval, §4).

## 4. Amendment process for skills (and for this charter)

Two paths. When in doubt, take the full path (rule N7 logic applies).

**Fast path — maintenance refresh.** Allowed without review when the edit ONLY: re-runs a
skill's existing Provenance commands and updates dated values/labels with the fresh date; or
fixes typos/formatting with zero meaning change. Requirements:

- [ ] Actually run the re-verification command; paste the new output/date into the skill.
- [ ] No rule, gate, threshold, trigger description, or cross-reference changes meaning.
- [ ] Commit message states "skill maintenance refresh, fast path".

**Full path — content or scope amendment** (`CC-CHARTER`). For anything else: changing what a
skill instructs, adding/removing sections, changing a `description` trigger, adding or retiring
a skill, or touching any §3 rule.

1. **Propose.** State: which skill(s), what changes, and why now (what evidence or need
   triggered it — cite it, per N5).
2. **Single-home check.** Confirm the edit does not duplicate a fact class homed in another
   skill and does not move a home without updating every cross-reference. The taxonomy map's
   home is the authoring brief at charter time; after that, the skills' own cross-references
   are the record. List skills whose references you checked.
3. **Verify.** Re-run the Provenance commands of every skill file touched; re-label claims with
   fresh dates. New claims get labels per N2. Anything you could not verify is labeled
   [GENERAL] or "candidate — verify before relying on".
4. **Record.** For scope changes (skill added/retired, gate changed, N-rule changed): write a
   decision-log entry per `fableopus-decision-log` stating old rule → new rule → why.
5. **Review and merge.** Owner approval, then the §2 `CC-CHARTER` gate. The amendment and the
   decision-log entry land in the same change.

**Explicitly not amendments** (no process needed): reading a skill; following a skill; quoting
a skill in a PR description.

## Provenance and maintenance

What was verified for this file, and how:

- Repo state at charter (zero commits, no refs; only `.git` at the discovery snapshot —
  `.claude/` and tool caches appeared during skill authoring) — directory listing in this
  container on 2026-07-07; empty-history facts cross-checked against the 2026-07-07
  repo-discovery findings (`git log --all`, `git ls-remote origin`) recorded in the
  authoring brief. [VERIFIED 2026-07-07]
- Secrets scan grep — executed 2026-07-07 against a scratchpad fixture: matched a planted
  `sk-ant-...` string (exit 0), returned exit 1 on the cleaned tree. [VERIFIED 2026-07-07]
- `uv run ruff check .` ("All checks passed!") and `uv run pytest -q` ("1 passed") — executed
  2026-07-07 in a scratch `uv init` project in this container (bootstrap details:
  `fableopus-build-and-env`). [VERIFIED 2026-07-07]
- `git diff --name-only <base>...HEAD` for classification input — standard git usage, not
  executed here. [GENERAL]
- Review-quorum choices (self-review vs one reviewer vs owner) — charter decisions
  (2026-07-07), not incident-derived; revisit via §4 once real change volume exists.

One-line re-verification commands (run from the repo root):

```bash
uv run ruff check .        # expect: All checks passed!
uv run pytest -q           # expect: all green
grep -rnE 'sk-ant-[A-Za-z0-9_-]{16,}' --exclude-dir=.git --exclude-dir=.venv .   # expect: exit 1, no output
ls .claude/skills/         # expect: skill dirs matching the cross-references used above
```

If a re-verification result differs from what this file claims, update the claim with a fresh
date via the §4 fast path — or the full path if the difference changes a gate.
