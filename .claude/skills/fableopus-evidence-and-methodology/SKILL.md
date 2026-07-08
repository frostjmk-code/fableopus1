---
name: fableopus-evidence-and-methodology
description: >
  Single home for eval statistics and the evidence discipline that turns a hunch into an accepted
  result. Load when: deciding how many eval runs (n) to do before trusting a pass rate; computing
  or quoting a confidence interval or pass@k; judging whether variant B actually beat variant A
  ("is 17/20 better than 14/20?"); writing a hypothesis and predicted numbers before an
  experiment; or promoting/retiring an experimental config flag. Do NOT load for pytest
  mechanics, mocking, or golden certification (fableopus-validation-and-qa), live failure triage
  (fableopus-debugging-playbook), cost/token measurement scripts
  (fableopus-diagnostics-and-tooling), or merge gates themselves (fableopus-change-control).
---

# Evidence and methodology — how a hunch becomes an accepted result

Charter document (2026-07-07). **No experiments have been run in this repo yet** — the rules
below are initial charter decisions, not lessons from past incidents. The statistics in §3 were
computed and cross-checked in this container on 2026-07-07 (see Provenance); the formulas
themselves are standard textbook statistics [GENERAL].

Division of labor: `fableopus-validation-and-qa` owns *what counts as evidence* (test tiers,
goldens, thresholds mechanics). This skill owns the *methodology*: the evidence bar a conclusion
must clear, the predict-first discipline, the statistics for nondeterministic (model-dependent)
results, and the lifecycle that takes an idea to "accepted" or "retired".

## 1. The evidence bar

A conclusion ("X causes Y", "variant B is better", "the bug is Z") is **accepted** in this repo
only when it clears both bars:

| Bar | Requirement | Fails when |
|---|---|---|
| B1 — One mechanism, all observations | A single stated mechanism explains EVERY observation, **including the negatives** — things that did NOT happen but would have under a rival mechanism | Any observation needs a second ad-hoc mechanism ("...and also the network was flaky") |
| B2 — Survives assigned refutation | A designated refutation pass (below) tried to break the conclusion and failed | Nobody actively tried to kill it before acceptance |

**Negatives are evidence.** "Cache hit ratio went up AND pass rate did not move" rules out
mechanisms that would have changed model behavior. Write down at least one prediction of the
form "if my mechanism is right, W will NOT change" — it is the cheapest rival-killer available.

**Assigned adversarial refutation** (charter rule 2026-07-07): before acceptance, one session or
agent is explicitly assigned to break the conclusion — the same session that formed it may do
this, but must switch roles and record the attempt. The refuter must do all of:

- [ ] Re-derive the numbers from raw artifacts (`runs/<id>/transcript.jsonl`, usage fields — see
      `fableopus-diagnostics-and-tooling`), not from the proposer's summary.
- [ ] Turn the mechanism OFF (config flag, revert, or control arm) and confirm the effect
      disappears. An effect that persists with the mechanism off refutes the mechanism.
- [ ] Hunt confounders: model ID drift, cache warm/cold state, retry counts, eval-set leakage,
      time-of-day rate limiting, prompt changes that rode along in the same diff [GENERAL list].
- [ ] Propose the strongest rival mechanism and check it against the observation list from B1.
- [ ] Record the attempt (in the PR or the decision-log entry) even when — especially when — it
      fails to break the conclusion.

**Real mini-example (the only real one so far):** DL-001, the 2026-07-07 discovery that this
repo is empty, was accepted only on two *independent* checks — `git log --all` (local: zero
commits) and `git ls-remote origin` (remote: zero refs) — because either alone has a rival
explanation (shallow/broken clone; local-only state). See `fableopus-decision-log` §6.
[VERIFIED 2026-07-07]

## 2. Predict the numbers BEFORE you run

Charter rule: a run is **evidence** only if its predictions were written down before it started.
A run without prior predictions is **exploration** — useful, allowed, but it can only generate
hypotheses, never accept them (post-hoc "predictions" fit noise) [GENERAL].

Fill this block in the experiment's DL entry or PR description first, then run:

```markdown
Hypothesis: <one falsifiable sentence>
Mechanism:  <WHY the numbers should move>
Predictions (written BEFORE running):
| metric | baseline (measured or expected) | predicted after | accept threshold |
|---|---|---|---|
| ...    | ...                             | ...             | ...              |
| <negative: a metric that must NOT move> | ... | unchanged | within its CI |
Kill condition: <one result that would prove the hypothesis wrong>
Sample size: n = <from §3.1 table> per arm
```

Decision rules after the run:

| Outcome | Verdict |
|---|---|
| Metric moved opposite to prediction | Hypothesis dead. Retire it (§4) — do not renegotiate the threshold |
| Moved in predicted direction, below accept threshold | Not accepted. Either retire, or write a NEW prediction block and re-run with larger n |
| Cleared threshold AND negatives held AND §1 refutation survived | Accepted — promote via §4 |
| You forgot to write predictions first | The run is exploration. Label it so; write predictions; re-run |

## 3. Statistics for nondeterministic evals — SINGLE HOME

Model-dependent evals are Bernoulli trials: each attempt passes or fails with some unknown
probability p. Everything below follows from that. Other skills (`fableopus-validation-and-qa`,
`fableopus-change-control`, `fableopus-reliability-campaign`) reference this section; do not
restate this math elsewhere.

Helper script (stdlib-only, shipped with this skill, all subcommands executed
[VERIFIED 2026-07-07]):

```bash
cd "$(git rev-parse --show-toplevel)"
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py ci 12 20
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py compare 14 20 17 20
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py passk 20 12 5
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py table
```

### 3.1 Pass-rate estimation and the honest sample-size table

Observed pass rate: p̂ = x/n (x passes out of n attempts). Two 95% confidence-interval formulas
[GENERAL, textbook]:

- **Wald (normal approximation)** — half-width `1.96 * sqrt(p̂(1-p̂)/n)`. Simple, but unreliable
  near p̂ = 0 or 1 and at small n (can exceed [0,1], undercovers).
- **Wilson score** (use this one) — interval center `(p̂ + z²/2n) / (1 + z²/n)`, half-width
  `(z / (1 + z²/n)) * sqrt(p̂(1-p̂)/n + z²/4n²)`, with z = 1.96. Behaves correctly near 0/1.

95% CI half-widths [VERIFIED 2026-07-07 — computed by `scripts/evalstats.py table` in this
container; Wilson implementation cross-checked by Monte Carlo coverage simulation, 50k trials
per cell, coverage 0.936–0.979 vs 0.95 nominal — the oscillation is expected for a discrete
distribution]:

| n | p̂ ≈ 0.5: Wald hw | p̂ ≈ 0.5: Wilson 95% CI | p̂ ≈ 0.9: Wald hw | p̂ ≈ 0.9: Wilson 95% CI |
|---|---|---|---|---|
| 10 | ±0.310 | [0.237, 0.763] | ±0.186 | [0.596, 0.982] |
| 20 | ±0.219 | [0.299, 0.701] | ±0.131 | [0.699, 0.972] |
| 50 | ±0.139 | [0.366, 0.634] | ±0.083 | [0.786, 0.957] |
| 100 | ±0.098 | [0.404, 0.596] | ±0.059 | [0.826, 0.945] |

Read it honestly: **at n=10, "90% pass rate" means "somewhere between 60% and 98%"**. At n=20 a
coin-flip-quality agent (p=0.5) can legitimately show anything from 30% to 70%.

**Minimum-n rule (charter, 2026-07-07):**

| Situation | Minimum n | Rationale |
|---|---|---|
| Quoting any pass rate at all | n ≥ 10, always written as `x/n` with its Wilson CI | Below 10 the CI spans most of [0,1] — the number is decoration |
| Eval evidence for a `CC-BEHAVIOR` merge (see `fableopus-change-control`) | n ≥ 20 per variant | Smallest n where a ±20-point claim is even testable (table above) |
| Claiming a specific rate within ±0.10 | n ≥ 100 (near p=0.5) or n ≥ 50 (near p=0.9) | Direct from the table |

**Independence caveat:** n must count *independent* trials. 20 attempts at ONE task estimate
that task's pass probability, not the suite's. For a suite-level rate, n = number of tasks (one
attempt each), or report per-task rates separately. Never pool repeated attempts at the same
task into a suite denominator [GENERAL].

### 3.2 pass@k

**Definition** [GENERAL]: pass@k = probability that at least one of k independent attempts at a
task passes. pass@1 is the plain per-attempt pass rate — the default product metric here,
because the product runs once, not k times. Use pass@k only when the product genuinely retries
k times.

**Unbiased estimator** [GENERAL — the standard estimator; naive "run k, did any pass" wastes
samples and has high variance]: run n ≥ k attempts, count c passes, then

```text
pass@k = 1 - C(n-c, k) / C(n, k)      (C = binomial coefficient; = 1 when n-c < k)
```

Examples [VERIFIED 2026-07-07 — `scripts/evalstats.py passk`]: n=20, c=12 gives
pass@1 = 0.600 (sanity: equals c/n) and pass@5 = 0.996. Note how fast pass@k saturates: a
mediocre per-attempt agent looks near-perfect at k=5. Quoting pass@5 where the product runs
once is oversell — banned by house style (`fableopus-docs-and-writing`).

### 3.3 Comparing two variants

Question: variant A passed x1/n1, variant B passed x2/n2 — is B actually better?

**Two-proportion z-test** [GENERAL, textbook]: with pooled rate p̄ = (x1+x2)/(n1+n2),

```text
z = (p̂2 - p̂1) / sqrt( p̄(1-p̄) · (1/n1 + 1/n2) )     |z| ≥ 1.96 → significant at 95%
```

```bash
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py compare 14 20 17 20
```

Worked numbers [VERIFIED 2026-07-07 — computed by the script above]:

| A | B | z | Verdict at 95% |
|---|---|---|---|
| 14/20 (0.70) | 17/20 (0.85) | 1.14 | NOT significant — a 15-point gap at n=20 proves nothing |
| 35/50 (0.70) | 43/50 (0.86) | 1.93 | Still (just) not significant |
| 70/100 (0.70) | 86/100 (0.86) | 2.73 | Significant |
| 19/20 (0.95) | 20/20 (1.00) | 1.01 | NOT significant — 20/20 is not "perfect", it is "n too small" |

Rule of thumb and its limits (charter):

- Quick screen: if the two Wilson CIs (§3.1) do **not** overlap, the difference is real (this is
  *more* conservative than the z-test). If they overlap, run the z-test; if |z| < 1.96, you have
  NOT shown a difference — say "no detected difference", never "B is slightly better".
- The z-test assumes independent trials, both variants on the SAME task distribution, and
  n·p̂ ≥ 5 and n·(1-p̂) ≥ 5 in each arm (the script warns when violated) [GENERAL].
- Planning honesty [VERIFIED 2026-07-07 — standard 80%-power sample-size formula, computed in
  this container]: detecting 0.70 vs 0.85 reliably needs ≈ 121 trials per arm; 0.80 vs 0.90
  needs ≈ 199. At n=20 per arm only huge effects (~30+ points) are detectable — design
  experiments accordingly or accept "no detected difference" as the likely outcome.
- Stronger design for the same budget [GENERAL]: run both variants on the SAME tasks (paired
  design) and count discordant tasks (A-pass/B-fail vs A-fail/B-pass); paired comparison
  (McNemar-style) needs fewer tasks than two independent arms. Candidate — adopt formally when
  the eval harness exists.

## 4. The idea lifecycle

Every behavior-affecting idea moves through these states. Skipping a state is a change-control
violation (`fableopus-change-control` N-rules).

| # | State | Entry requirement | Artifact | Exit |
|---|---|---|---|---|
| 1 | Idea | A sentence and a suspicion | Note in PR/DL draft | Someone writes the §2 block |
| 2 | Hypothesis | §2 prediction block written, with numbers and kill condition, BEFORE any run | The filled §2 block | Experiment starts |
| 3 | Experiment | Behind an **experimental** config flag with a decide-by date, default = old behavior — flag mechanics per `fableopus-config-and-flags` | Flag + catalog row + runs under `runs/` (`fableopus-run-and-operate`) | Measured against §3 with the §1 refutation pass |
| 4a | Accepted | Cleared §2 thresholds, negatives held, refutation survived | `CC-BEHAVIOR` change per `fableopus-change-control`: flag promoted to prod-intent (or default flipped), eval numbers in the PR | Becomes the new baseline |
| 4b | Retired | Kill condition hit, threshold missed twice, or decide-by date passed without evidence | DL entry per `fableopus-decision-log` recording hypothesis, numbers, and WHY — then the flag is deleted | Never re-tried without citing the DL entry |

Charter rules: an experiment with no decide-by date is a defect (see `fableopus-config-and-flags`
catalog rules). "Retired" is a success state — a logged dead end is paid-for knowledge; an
unlogged one is a future re-run of the same failure.

## 5. Worked example — ILLUSTRATIVE ONLY

**Every number in this section is invented for illustration.** No such experiment has been run;
no golden suite exists yet [VERIFIED 2026-07-07 — no `tests/` in the working tree]. This shows
the *shape* of a correct experiment. Price/caching facts used: Opus 4.8 input $5/M; cache reads
≈0.1×, writes ≈1.25× (5m TTL); min cacheable prefix 4096 tokens; hits visible in
`usage.cache_read_input_tokens` [API-DOC, cache date 2026-06-24].

**Idea:** "Prompt caching should cut cost on our golden suite."

**Hypothesis block (written first):** Suppose an (illustrative) suite of 40 tasks averaging
30k prompt tokens each, sharing a 20k-token stable prefix (tools + system prompt).

```markdown
Hypothesis: enabling cache_control on the shared prefix cuts suite input cost ≥ 50%.
Mechanism: 20k of 30k prompt tokens are a byte-identical prefix; run 1 writes it (1.25×),
           runs 2–40 read it (0.1×), within the 5m TTL.
Predictions:
| metric | baseline | predicted | accept threshold |
|---|---|---|---|
| suite input cost | $6.00 | $2.52 (arithmetic verified 2026-07-07) | ≤ $3.00 |
| cache_read_input_tokens, runs 2–40 | 0 | ≈20k per run | > 0 on ≥ 35/39 runs |
| suite pass rate (negative) | 30/40 | unchanged | within Wilson CI of 30/40 = [0.60, 0.86] |
Kill condition: cache_read_input_tokens stays 0 with the flag on.
Sample size: cost is deterministic given hits (n = 1 suite run per arm suffices);
             the pass-rate NEGATIVE uses n = 40 tasks → §3.1 CI applies.
```

**Measure:** run the suite once with the experimental flag off, once on (same 5-minute window
or 1h TTL — TTL expiry between runs is a known confounder [API-DOC]). Sum usage fields from
`runs/<id>/transcript.jsonl` with the `fableopus-diagnostics-and-tooling` scripts — never from
memory of what it "should" cost.

**Refute (assigned pass, per §1):** re-derive cost from raw usage fields; confirm the saving
disappears with the flag off; confirm hits are real (`cache_read_input_tokens > 0`) and not a
cheaper bill from, say, fewer retries; check the prefix for silent invalidators (timestamps,
UUIDs, unsorted `json.dumps`) [API-DOC]; confirm the prefix exceeds the 4096-token minimum;
confirm pass rate stayed inside its CI (a pass-rate *change* would refute the "prefix-only"
mechanism — caching must not alter model output).

**Decide:** thresholds cleared + negatives held + refutation survived → state 4a: promote the
flag via `fableopus-change-control` as `CC-BEHAVIOR` with the numbers in the PR. Kill condition
hit → state 4b: DL entry (likely root cause: prefix under 4096 tokens, an invalidator, or TTL
expiry — triage via `fableopus-debugging-playbook`), then delete the flag.

## 6. When NOT to use this skill

| You need | Go to |
|---|---|
| Pytest conventions, mocking the Anthropic client, golden certification, threshold mechanics | `fableopus-validation-and-qa` |
| Whether a diff needs eval evidence at all; merge gates; change classes | `fableopus-change-control` |
| Scripts to measure cost/tokens/latency from a transcript | `fableopus-diagnostics-and-tooling` |
| Live triage of a failing API call or flaky test | `fableopus-debugging-playbook` |
| Adding/retiring the experimental flag itself (Settings field, catalog row) | `fableopus-config-and-flags` |
| Recording a retired idea or investigation | `fableopus-decision-log` |
| Claude API caching/pricing facts cited above | `claude-agents-reference` |
| Which experiment to run next (campaign phases) | `fableopus-reliability-campaign` |

## Provenance and maintenance

Authored 2026-07-07 as a charter document; zero experiments and zero eval runs existed in the
repo. Sources: statistics formulas are textbook [GENERAL]; every numeric table in §3 was
computed in this container on 2026-07-07 by `scripts/evalstats.py` (shipped with this skill,
stdlib-only, all four subcommands executed); the Wilson implementation was additionally
cross-checked by a 50k-trial Monte Carlo coverage simulation (coverage 0.936–0.979 vs 0.95
nominal — expected oscillation for a discrete distribution). §5 is arithmetic on invented
inputs, labeled ILLUSTRATIVE; API pricing/caching facts are [API-DOC, cache 2026-06-24] and
homed in `claude-agents-reference`. DL-001 facts per `fableopus-decision-log`.

Re-verification one-liners (run from the repo root):

```bash
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py table   # must reproduce the §3.1 table
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py compare 14 20 17 20  # must print z = 1.14, not significant
python3 .claude/skills/fableopus-evidence-and-methodology/scripts/evalstats.py passk 20 12 5        # must print 0.9964
python3 - <<'EOF'  # Monte Carlo coverage spot-check of the Wilson interval (~0.95 expected)
import random, sys; sys.path.insert(0, ".claude/skills/fableopus-evidence-and-methodology/scripts")
from evalstats import wilson; random.seed(42)
hits = sum(1 for _ in range(20000) if (lambda x: wilson(x/20, 20)[0] <= 0.9 <= wilson(x/20, 20)[1])(sum(random.random() < 0.9 for _ in range(20))))
print(hits/20000)
EOF
ls .claude/skills/ | grep -c fableopus  # sibling skills referenced above still exist
```

If model prices or caching multipliers change upstream, §5's illustrative arithmetic must be
recomputed — but fix the source facts in `claude-agents-reference` first (single-home rule).
