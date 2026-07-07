---
name: fableopus-validation-and-qa
description: >-
  Load when you must decide what counts as EVIDENCE in this repo, write or run tests
  (`uv run pytest -q`), add a unit test or a model-dependent eval, mock the Anthropic client
  so tests run without an API key, certify or look up a golden transcript, or set/change an
  acceptance threshold. Also load when asked "is this tested?", "did the change actually
  work?", or when a test fails to collect/deselects unexpectedly. Do NOT load for the
  statistics of nondeterministic evals (see fableopus-evidence-and-methodology), for change
  gating/merge rules (fableopus-change-control), for environment bootstrap or pytest
  install issues (fableopus-build-and-env), or for Claude API request semantics
  (claude-agents-reference).
---

# fableopus-validation-and-qa: what counts as evidence

Single home for: the evidence ladder, pytest layout/naming conventions, the how-to-add-a-test
checklist, the golden/certified artifact inventory, and acceptance-threshold discipline.

**Status note [VERIFIED 2026-07-07]:** the repository is greenfield (zero commits at charter
time; no `tests/` directory, no goldens, no thresholds exist yet). Every rule below is an
**initial charter decision (2026-07-07), not incident-derived** — there is no project history
to derive lessons from, and none may be invented. Commands marked [VERIFIED 2026-07-07] were
executed end-to-end in this container class (Linux 6.18.5, uv 0.8.17, project-local
pytest 9.1.1, anthropic 0.116.0, httpx 0.28.1) in a scratch project built with the prescribed
bootstrap from `fableopus-build-and-env`.

## 1. The evidence ladder

"Evidence" is anything you cite to claim a change works. Rank every claim on this ladder and
cite the rung explicitly. Charter rule (2026-07-07).

| Rung | Name | Deterministic? | Needs API key? | What it can prove | Minimum bar to count as evidence |
|---|---|---|---|---|---|
| E0 | Eyeball / anecdote ("I ran it once and it looked fine") | — | — | Nothing | **Not admissible.** One live success is an anecdote, not evidence. |
| E1 | Unit test (mocked client, offline) | Yes | No | Code logic: parsing, control flow, error handling, config wiring | `uv run pytest -q` exits 0 and the test is committed |
| E2 | Contract test (real SDK types over a mock transport; golden replay) | Yes | No | Request/response wiring against real `anthropic` SDK models; conformance to a certified golden artifact | Same as E1 |
| E3 | Model-dependent eval (live API) | **No** | Yes | End-to-end behavior of prompts/models/params | Pre-declared numeric threshold (§5) + repeated runs + statistics — the math (sample size, pass@k, confidence intervals) lives in `fableopus-evidence-and-methodology`, the single home; do not restate it here or anywhere else |

Rules:

- Match the rung to the claim. A logic change needs E1. SDK-integration wiring needs E2.
  Anything that alters LLM behavior (prompt text, model ID, thinking/effort params, tool
  definitions) needs E3 — a passing E1/E2 suite says *nothing* about model behavior.
- E3 results are nondeterministic [GENERAL — inherent to LLM sampling]. Never report a single
  E3 run as pass/fail; report a rate over N runs against a pre-declared threshold (§5).
- Which changes require which evidence class before merge is gated by
  `fableopus-change-control` — this skill defines the rungs, that skill decides when each is
  mandatory.

## 2. Test layout and naming conventions (charter, 2026-07-07)

| Convention | Rule |
|---|---|
| Location | All tests under `tests/` at the repo root. No `__init__.py` needed — pytest collects fine without one [VERIFIED 2026-07-07]. |
| File names | `tests/test_<topic>.py`. Files not matching `test_*.py` are NOT collected — a `tests/helper.py` containing `test_*` functions is silently ignored [VERIFIED 2026-07-07]. Use non-`test_` names deliberately for shared helpers, never for tests. |
| Function names | `def test_<behavior>() -> None:` — describe the behavior, not the function under test. |
| Golden artifacts | `tests/goldens/<name>/` (see §4). Runtime transcript/log output locations are `fableopus-run-and-operate`'s home, not this one. |
| Default = deterministic | The default `uv run pytest -q` run must pass offline with no API key. Anything live is opt-in via the `eval` marker below. |
| Invocation | Always `uv run pytest`, never bare `pytest` — the system pytest (9.0.2) is not the project pytest (9.1.1) and cannot see project deps. Full trap table in `fableopus-build-and-env`. |

### pytest configuration (prescribed `pyproject.toml` block)

Executed and verified in a scratch project [VERIFIED 2026-07-07, pytest 9.1.1]:

```toml
[tool.pytest.ini_options]
addopts = "-m 'not eval' --strict-markers"
markers = [
    "eval: model-dependent, nondeterministic; needs ANTHROPIC_API_KEY and a token budget",
]
```

Observed behavior of this exact block [VERIFIED 2026-07-07]:

| Command | Observed result |
|---|---|
| `uv run pytest -q` | Runs deterministic tests only; `eval`-marked tests reported as `deselected` |
| `uv run pytest -q -m eval` | Runs ONLY `eval`-marked tests — the command-line `-m` overrides the `addopts` selection, no `--override-ini` needed |
| `uv run pytest -q tests/test_x.py::test_name` | Runs a single test |
| Typo'd marker (e.g. `@pytest.mark.evaal`) | `--strict-markers` turns it into a collection ERROR (`'evaal' not found in markers`) instead of silently running the test in the wrong bucket |
| Zero tests collected | Exit code 5 — treat as failure, not pass (trap details in `fableopus-build-and-env`) |

### How to add a test (checklist)

- [ ] Create `tests/test_<topic>.py`; name the function for the behavior it pins down.
- [ ] Keep it deterministic: no network, no API key, no sleeps, no wall-clock or RNG
      dependence. Mock the client per §3.
- [ ] If it genuinely needs the live API, mark it `@pytest.mark.eval` and give it a
      pre-declared threshold (§5). Never let a live call hide in the default run.
- [ ] Run `uv run pytest -q` — expect previous count + 1 passed, exit 0.
- [ ] Prove keylessness: `env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN uv run pytest -q`
      must still pass [VERIFIED 2026-07-07 — this container has no `ANTHROPIC_API_KEY` set,
      so the default suite ran genuinely keyless].
- [ ] Classify and gate the change via `fableopus-change-control` (test-only diffs are still
      diffs).

## 3. Mocking the Anthropic client without an API key

The patterns below are [GENERAL] engineering practice — standard dependency injection and
httpx transport mocking, not project-derived. However, both exact snippets were executed on
2026-07-07 in the scratch project (anthropic 0.116.0, httpx 0.28.1, pytest 9.1.1, no
`ANTHROPIC_API_KEY` in the environment) and passed [VERIFIED 2026-07-07].

### Pattern A — dependency injection with a fake (prefer this)

Write code under test to take the client as a parameter; hand it a `MagicMock` in tests.
Fast, zero network machinery, asserts on the exact request kwargs:

```python
from unittest.mock import MagicMock


def test_ask_with_fake_client() -> None:
    fake = MagicMock()
    fake.messages.create.return_value = MagicMock(content=[MagicMock(text="stubbed")])

    assert ask(fake, "hello") == "stubbed"          # ask() is the code under test
    kwargs = fake.messages.create.call_args.kwargs
    assert kwargs["model"] == "claude-opus-4-8"
```

Limitation [GENERAL]: a `MagicMock` accepts any attribute, so it cannot catch a misspelled
response field. Use Pattern B when the SDK's own parsing/validation is part of what you test.

### Pattern B — real client over `httpx.MockTransport`

Constructs a genuine `anthropic.Anthropic` client whose HTTP layer is replaced, so the real
SDK request building and response parsing run — offline. The `api_key` is a throwaway string
that never leaves the process:

```python
import anthropic
import httpx


def _handler(request: httpx.Request) -> httpx.Response:
    assert request.url.path == "/v1/messages"
    return httpx.Response(200, json={
        "id": "msg_test_01", "type": "message", "role": "assistant",
        "model": "claude-opus-4-8",
        "content": [{"type": "text", "text": "mocked reply"}],
        "stop_reason": "end_turn", "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    })


def test_real_client_mock_transport() -> None:
    client = anthropic.Anthropic(
        api_key="test-key-not-real",
        http_client=httpx.Client(transport=httpx.MockTransport(_handler)),
    )
    resp = client.messages.create(
        model="claude-opus-4-8", max_tokens=64,
        messages=[{"role": "user", "content": "hi"}],
    )
    assert resp.content[0].text == "mocked reply"
    assert resp.stop_reason == "end_turn"
```

The JSON shape above parses cleanly under anthropic 0.116.0 [VERIFIED 2026-07-07]. For the
full catalog of stop reasons, usage fields, and response semantics your mocks should imitate,
see `claude-agents-reference` (single home for API facts) — do not invent response fields.

Mocking rules (charter, 2026-07-07):

- Never put a real key in a test, fixture, or mock — placeholder strings only. Key hygiene
  rules live in `fableopus-build-and-env`.
- Mock at the boundary you are testing: Pattern A for your logic, Pattern B for SDK wiring.
  Do not monkeypatch deep SDK internals [GENERAL — brittle across SDK upgrades].
- A mocked test is E1/E2 evidence only. It cannot prove model behavior — that is E3.

## 4. Golden / certified artifact inventory

A **golden transcript** is a stored, human-certified request/response record used as an
offline reference in E2 tests (jargon defined here once).

### Inventory

**EMPTY at charter time [VERIFIED 2026-07-07]** — the repo has no `tests/` directory and no
certified artifacts of any kind. This table is the registry; it currently has zero entries:

| # | Name | Path | Certified on | Model ID pinned | Purpose |
|---|---|---|---|---|---|
| — | *(none yet)* | — | — | — | — |

Do not cite "the goldens" anywhere until this table has rows.

### Procedure to certify the first golden transcript (charter, 2026-07-07 — untested until first use; mark it re-verified once exercised)

1. **Declare purpose first.** Write one sentence: what future regression this golden must
   catch. No purpose, no golden.
2. **Generate with fully pinned parameters.** Exact model ID (e.g. `claude-opus-4-8` — exact
   IDs, no date suffixes [API-DOC, cache 2026-06-24]), effort, thinking config, full message
   list. Capture the complete request AND response, including `usage`.
3. **Human certification.** The owner reads the entire transcript and confirms it is correct
   and exemplary. Certification is a human act — never auto-certify a transcript because a
   script liked it.
4. **Store** at `tests/goldens/<name>/transcript.json` plus `metadata.json` recording: model
   ID, generation date, full request params, `anthropic` SDK version, certifier, purpose
   sentence.
5. **Add a deterministic replay test** `tests/test_golden_<name>.py` that validates code
   behavior against the stored artifact offline (E2 — no live call).
6. **Register it** in the inventory table above, via the skill-amendment process in
   `fableopus-change-control`.
7. **Know the limit.** A golden proves your code still handles a certified interaction; it
   does NOT prove the live model still behaves that way — model drift detection is an E3
   eval question.

## 5. Acceptance-threshold discipline (charter, 2026-07-07)

| Rule | Detail |
|---|---|
| Numeric only | A threshold is a number with a metric definition and sample size, e.g. "task success >= 0.90 over N=30 runs". "Good enough", "mostly works", "seems reliable" are not thresholds. |
| Pre-declared | The threshold must be written down (in the registry below and/or the eval test) BEFORE the runs it judges are executed. A threshold chosen after seeing results is not evidence — it is curve-fitting the bar to the outcome. |
| Fully specified | Each entry records: metric definition, value, sample size N, exact model ID + request params, declaration date. Undated or model-unpinned thresholds are invalid. |
| Changed only via change-control | Raising, lowering, or re-scoping any threshold is a behavior-class change gated by `fableopus-change-control`. Never edit a threshold in the same PR as the change it would judge. |
| Statistics | How to pick N, compute pass@k, and attach confidence intervals is owned by `fableopus-evidence-and-methodology` — consult it before declaring any threshold; do not restate its math here. |

### Threshold registry

**EMPTY at charter time [VERIFIED 2026-07-07]** — no thresholds have been declared yet:

| # | Metric | Threshold | N | Model + params | Declared | Status |
|---|---|---|---|---|---|---|
| — | *(none yet)* | — | — | — | — | — |

## 6. When NOT to use this skill

| You actually need... | Go to |
|---|---|
| Sample sizes, pass@k, confidence intervals, hypothesis discipline for evals | `fableopus-evidence-and-methodology` |
| Whether a change needs review, which evidence class gates a merge, amending this skill | `fableopus-change-control` |
| Installing/bootstrapping pytest, uv, `.venv`, API-key setup, exit-code-5 trap details | `fableopus-build-and-env` |
| Claude API facts: model IDs, params, stop reasons, streaming, caching | `claude-agents-reference` |
| Triage of a live failure (rate limits, tool loops, context overflow) | `fableopus-debugging-playbook` |
| Measuring tokens/cost/latency, inspecting transcripts | `fableopus-diagnostics-and-tooling` |
| Where runtime logs and transcripts are written | `fableopus-run-and-operate` |
| Recording an investigation or decision | `fableopus-decision-log` |

## Provenance and maintenance

Verified on 2026-07-07 in a scratch project bootstrapped per `fableopus-build-and-env`
(uv 0.8.17, project-local pytest 9.1.1, anthropic 0.116.0, httpx 0.28.1): the pytest config
block in §2 (default deselection of `eval` tests, `-m eval` override, single-test selection,
`--strict-markers` collection error on typo'd markers, non-`test_*.py` files not collected),
and both §3 mock snippets passing with `ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN` unset. The
mocking *patterns* themselves are [GENERAL] practice. [API-DOC] items are from the official
Claude API pack, cache date 2026-06-24. The empty inventories in §4/§5 and the empty-repo
status were verified against the working tree on 2026-07-07. The golden-certification
procedure (§4) has never been exercised — it is a charter procedure, candidate until first
use. Everything else is an initial charter decision, not project history.

Re-verify anything that may have drifted (run from the repo root once the project exists):

```bash
uv run pytest --version                                   # expect pytest 9.1.1 (project-local)
uv run python -c "import anthropic, httpx; print(anthropic.__version__, httpx.__version__)"  # expect 0.116.0 0.28.1
uv run pytest -q                                          # deterministic suite: all pass, eval tests deselected, exit 0
env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN uv run pytest -q   # must still pass — proves the default suite is keyless
grep -A3 'tool.pytest.ini_options' pyproject.toml         # addopts must contain "-m 'not eval' --strict-markers"
ls tests/goldens/ 2>/dev/null || echo "no goldens yet"    # must match the §4 inventory table
```

If a re-verification command disagrees with this file, update the affected section with a new
[VERIFIED <date>] stamp via the amendment process in `fableopus-change-control`.
