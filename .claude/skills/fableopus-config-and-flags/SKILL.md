---
name: fableopus-config-and-flags
description: >
  Load when adding, reading, renaming, or changing ANY config value, flag, default, env var, or
  .env entry in fableopus — anything touching the Settings class, a FABLEOPUS_* variable,
  defaults for model / max_tokens / effort / streaming / run_artifacts_dir / cost budget, or when
  deciding whether something should be configurable at all, or when checking that this catalog
  still matches the code. Do NOT load for: API key bootstrap and .gitignore traps
  (fableopus-build-and-env), the WHY behind the one-Settings-object rule and layer boundaries
  (fableopus-architecture-contract), Claude API parameter semantics (claude-agents-reference),
  or change gates themselves (fableopus-change-control).
---

# fableopus config and flags — charter and catalog

**Status banner [VERIFIED 2026-07-07]:** the repository contains no application code yet
(`git log --all` shows zero commits; no `src/` exists). Everything below is the **initial
charter** for the config system — the *prescribed* convention and the *charter default set* of
settings — not a description of existing flags. The convention itself was executed end-to-end
in this container class on 2026-07-07 (see Provenance). Charter rule (2026-07-07), not
incident-derived. **Do not treat any row of the catalog as "already in the code" until the
drift check in §5 passes against a real `src/fableopus/settings.py`.**

This skill is the **single home** for: the settings catalog, the add-a-setting checklist, and
catalog-vs-code drift detection. The architectural decision that mandates this mechanism
(D1: config exclusively via pydantic-settings) is homed in `fableopus-architecture-contract`.

## 1. The convention (how config works here)

Definitions, once: **pydantic-settings** is the pydantic extension that populates a typed
`BaseSettings` class from environment variables and `.env` files with validation.
A **flag** here means any field on that class — there is no second flag mechanism.

Rules (each is a charter rule, 2026-07-07):

| # | Rule | Enforced how |
|---|---|---|
| C1 | Exactly ONE `BaseSettings` subclass, named `Settings`, in `src/fableopus/settings.py`. No other module defines settings classes. | Drift check §5; invariant per `fableopus-architecture-contract` |
| C2 | Env prefix is `FABLEOPUS_` (field `model` ⇢ env var `FABLEOPUS_MODEL`). Exception: the API key binds the standard SDK name `ANTHROPIC_API_KEY` via `validation_alias` — an alias bypasses the prefix [VERIFIED 2026-07-07]. | Code review; §5 greps |
| C3 | `.env` file loading enabled (`env_file=".env"`). `.env` is never committed — the gitignore trap and key handling are homed in `fableopus-build-and-env`. | `fableopus-build-and-env` §4 checklist |
| C4 | Every other module imports the one settings object via `get_settings()`. **No `os.environ` / `os.getenv` anywhere outside `settings.py`.** | Grep in §5 (empty output = clean) |
| C5 | Secrets are `SecretStr` — masked in `repr()`/logs, unwrapped only at the client-construction point with `.get_secret_value()` [VERIFIED 2026-07-07: repr shows `SecretStr('**********')`]. | Code review + secrets scan (see `fableopus-change-control`) |
| C6 | Every configurable axis has a row in the catalog (§3). If it is not in the table, it is not configurable — add the row in the same PR that adds the field. | Add-a-setting checklist §4; diff check §5 |

### Canonical `Settings` class (executed as written, 2026-07-07)

This exact class ran against pydantic 2.13.4 / pydantic-settings 2.14.2 under
`uv run` and passed all semantic checks in §2 [VERIFIED 2026-07-07]:

```python
"""src/fableopus/settings.py — the ONLY config surface (see fableopus-config-and-flags)."""
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FABLEOPUS_",
        env_file=".env",
        extra="ignore",
    )

    # Secret: validation_alias bypasses the prefix so the standard SDK var name works.
    anthropic_api_key: SecretStr = Field(
        default=SecretStr(""), validation_alias="ANTHROPIC_API_KEY"
    )

    model: str = "claude-opus-4-8"
    max_tokens: int = 4096
    effort: Literal["low", "medium", "high", "xhigh", "max"] = "high"
    streaming: bool = True
    run_artifacts_dir: Path = Path("runs")
    cost_budget_usd: Optional[float] = None
    log_level: str = "INFO"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
```

`get_settings()` returns the same cached instance on every call [VERIFIED 2026-07-07].
Consequence [GENERAL]: env changes after first call are invisible — in tests, construct
`Settings(...)` directly or call `get_settings.cache_clear()`.

## 2. Verified semantics you can rely on

All rows [VERIFIED 2026-07-07] against pydantic-settings 2.14.2, Python 3.11.15, via `uv run`:

| Behavior | What was observed |
|---|---|
| Precedence | init kwarg > real env var > `.env` value > field default. Each adjacent pair tested (e.g. `FABLEOPUS_MODEL` in the environment beats the `.env` line; `Settings(model=...)` beats the env var). |
| Type coercion | `FABLEOPUS_MAX_TOKENS=8192` ⇢ `int` 8192; `FABLEOPUS_STREAMING=false` ⇢ `bool` False. |
| Literal validation | `FABLEOPUS_EFFORT=turbo` raises `pydantic.ValidationError` at construction — bad config fails at startup, not mid-run. |
| Secret masking | `repr(settings)` never contains the key; `SecretStr('**********')` shown; `.get_secret_value()` returns the real value. |
| Alias vs prefix | With `validation_alias="ANTHROPIC_API_KEY"`, the field ignores `FABLEOPUS_ANTHROPIC_API_KEY` and binds only `ANTHROPIC_API_KEY`. |
| Introspection | `sorted(Settings.model_fields)` lists every field name — this powers the drift check in §5. |

## 3. The catalog — charter default set (2026-07-07)

**Honesty note:** none of these fields exist in code yet. This is the default set the charter
commits to; each becomes real only when `settings.py` lands and §5 confirms it. Rows must be
kept in this exact format — the drift check greps lines starting with ``| `field_name` |``.

Status legend: **prod-intent** = expected to survive into the production config; **experimental**
= exists to run experiments, carries an expiry (decide-by) date, and is retired or promoted via
the idea lifecycle in `fableopus-evidence-and-methodology`.

| Field | Env var | Type / allowed values | Charter default | Status | Guard |
|---|---|---|---|---|---|
| `anthropic_api_key` | `ANTHROPIC_API_KEY` (alias — no prefix) | `SecretStr` | `""` (empty) | prod-intent | Never logged (C5); client wrapper must fail fast with a clear message when empty [charter intent, unenforced until code exists] |
| `model` | `FABLEOPUS_MODEL` | `str`, exact model ID | `claude-opus-4-8` [API-DOC 2026-06-24: default model for new code; exact IDs, no date suffixes] | prod-intent | Changing the default is `CC-BEHAVIOR` (model IDs alter LLM behavior — see `fableopus-change-control`) |
| `max_tokens` | `FABLEOPUS_MAX_TOKENS` | `int` > 0 | `4096` — deliberately conservative cost cap pending Phase-2 baselines (`fableopus-reliability-campaign`); lower than the [GENERAL] guidance defaults in `claude-agents-reference` §4 on purpose | prod-intent | [API-DOC] streaming required in practice above ~16000 (SDK timeout guard) — the wrapper **auto-switches to streaming** above that threshold, even with `streaming=False`; behavior single-homed in `fableopus-architecture-contract` INV-6 [charter intent, unbuilt] |
| `effort` | `FABLEOPUS_EFFORT` | `Literal["low","medium","high","xhigh","max"]` | `high` [API-DOC: API default; `xhigh` recommended for coding/agentic] | prod-intent | Literal type rejects unknown values at startup [VERIFIED 2026-07-07] |
| `streaming` | `FABLEOPUS_STREAMING` | `bool` | `True` | prod-intent | See `max_tokens` guard; API semantics homed in `claude-agents-reference` |
| `run_artifacts_dir` | `FABLEOPUS_RUN_ARTIFACTS_DIR` | `Path` | `runs` (repo-relative) | prod-intent | Directory layout and what gets written there is homed in `fableopus-run-and-operate` |
| `cost_budget_usd` | `FABLEOPUS_COST_BUDGET_USD` | `Optional[float]` ≥ 0 | `None` (= no ceiling) | experimental — decide by first eval campaign (see `fableopus-reliability-campaign`) | Intended semantics: client wrapper refuses new API calls once accumulated cost exceeds the ceiling [charter intent — enforcement code does not exist; do not claim this guard works until `fableopus-validation-and-qa` has a test for it] |
| `log_level` | `FABLEOPUS_LOG_LEVEL` | `str`, stdlib logging level name | `INFO` | prod-intent | Logging conventions homed in `fableopus-run-and-operate` |

Catalog rules:

- One row per field, same order as the class where practical.
- An **experimental** row without a decide-by date is a defect — flag it, then add the
  missing date via the `fableopus-change-control` §4 amendment process (full path: a
  decide-by date changes meaning, so it is never a drive-by skill edit — non-negotiable N4).
- Removing a row = removing a field = at least `CC-CODE`, and `CC-BEHAVIOR` if any runtime
  path read it (see `fableopus-change-control` for class definitions).
- Open charter question (mirrored from `fableopus-architecture-contract`, not resolved here):
  per-run overrides for eval sweeps vs the single cached global. Until decided, pass explicit
  `Settings(...)` instances inside the eval harness rather than mutating the global. [GENERAL]

## 4. Add-a-setting checklist

Run top to bottom; do not skip steps. "Done" means the command output is captured, not "should pass".

- [ ] 1. **Justify configurability.** Write one sentence: who flips this and why. If nobody
      flips it, hardcode it instead — every axis is test-matrix surface [GENERAL].
- [ ] 2. **Classify the change** per `fableopus-change-control`: new field whose default
      preserves current behavior ⇢ at least `CC-CODE`; anything touching model IDs, effort,
      max_tokens, prompts, or tool wiring ⇢ `CC-BEHAVIOR`.
- [ ] 3. **Define the field in `Settings`** — narrowest type that validates (prefer `Literal`
      over `str`, `Path` over `str`), explicit default, `SecretStr` if secret.
- [ ] 4. **Default = current behavior.** The moment the field lands, a deployment with no env
      changes must behave identically to before [GENERAL].
- [ ] 5. **Add the catalog row** (§3, exact ``| `name` |`` format) in the SAME change: env var,
      type, default, prod-intent vs experimental (+ decide-by date), guard.
- [ ] 6. **Test it** per `fableopus-validation-and-qa` conventions — minimum two cases:
      default value with env unset, and `FABLEOPUS_<NAME>` override observed to take effect
      (pattern in §2 was verified working 2026-07-07).
- [ ] 7. **Run the drift check** (§5) — `diff` output must be empty.
- [ ] 8. **Update `.env.example`** if the setting is one operators commonly set
      (`.env.example` conventions homed in `fableopus-build-and-env`).
- [ ] 9. **Skill edit gate:** editing this SKILL.md is itself a change — follow the amendment
      procedure in `fableopus-change-control`.

## 5. Drift detection — catalog vs code

Flags drift. Run these from the repo root whenever you touch config, and periodically. All
command mechanics below were executed against a scratch copy of the canonical class on
2026-07-07 [VERIFIED 2026-07-07]; until `src/fableopus/settings.py` exists in this repo, step 1
fails with `ModuleNotFoundError` — that failure is itself the honest signal that the catalog is
still charter-only.

```bash
# 1. Code truth: every field the Settings class actually has.
uv run python -c "from fableopus.settings import Settings; print('\n'.join(sorted(Settings.model_fields)))"

# 2. Catalog truth: every field this skill documents (rows starting '| `name` |').
grep -oE '^\| `[a-z_]+`' .claude/skills/fableopus-config-and-flags/SKILL.md | tr -d '`| ' | sort -u

# 3. Drift = any diff output. Empty output = catalog and code agree.
diff <(uv run python -c "from fableopus.settings import Settings; print('\n'.join(sorted(Settings.model_fields)))") \
     <(grep -oE '^\| `[a-z_]+`' .claude/skills/fableopus-config-and-flags/SKILL.md | tr -d '`| ' | sort -u)

# 4. Convention breach: env access outside settings.py. Empty output = clean (rule C4).
grep -rnE 'os\.(environ|getenv)' src/ --include='*.py' | grep -v 'settings\.py'

# 5. Library baseline (charter: pydantic 2.13.4, pydantic-settings 2.14.2).
uv run python -c "import pydantic, pydantic_settings; print(pydantic.__version__, pydantic_settings.__version__)"
```

Interpretation table:

| Observation | Meaning | Action |
|---|---|---|
| Step 3 shows a field only in code | Undocumented flag | Add the catalog row (checklist step 5) or delete the field |
| Step 3 shows a field only in the catalog | Charter-only or removed field | Implement it, or move the row to a "retired/planned" note — never leave a phantom row unlabeled |
| Step 4 prints any line | Someone bypassed `Settings` | Route the value through a `Settings` field; classify per `fableopus-change-control` |
| Step 5 major-version jump | Semantics in §2 may no longer hold | Re-run the §2 verification pattern before trusting precedence/coercion claims |

## 6. When NOT to use this skill

| If you need... | Go to |
|---|---|
| Creating `.env`, gitignore trap, API key setup, uv bootstrap, dependency policy | `fableopus-build-and-env` |
| WHY config is one pydantic-settings object; layer boundaries; ADRs | `fableopus-architecture-contract` |
| What `effort` / `max_tokens` / `streaming` / model IDs mean at the API level, pricing | `claude-agents-reference` |
| Change classes, gates, review rules, amending this skill | `fableopus-change-control` |
| Where run artifacts and logs actually go; cost tracking in operation | `fableopus-run-and-operate` |
| pytest conventions for the settings tests in checklist step 6 | `fableopus-validation-and-qa` |
| Experiment-flag lifecycle (promote or retire an experimental setting) | `fableopus-evidence-and-methodology` |

## Provenance and maintenance

- Repo state (empty, zero commits) checked 2026-07-07 per the shared discovery
  (`fableopus-decision-log` Entry #001). Everything here is charter, not history.
- The canonical `Settings` class and every §2 semantic (precedence including init-kwarg >
  env > `.env` > default, int/bool coercion, `Literal` rejection via `ValidationError`,
  `SecretStr` masking, `validation_alias` bypassing `env_prefix`, `model_fields`
  introspection, `lru_cache` accessor identity) were executed in this container on
  2026-07-07 with pydantic 2.13.4 / pydantic-settings 2.14.2 under `uv run` (uv 0.8.17,
  Python 3.11.15) [VERIFIED 2026-07-07].
- Drift-check greps (§5 steps 2 and 4) executed 2026-07-07 against this file and a scratch
  `src/` tree containing a deliberate violation — the violation was flagged, `settings.py`
  correctly excluded [VERIFIED 2026-07-07].
- Model ID `claude-opus-4-8`, effort values/default, and the ~16000-token streaming guard are
  [API-DOC, cache date 2026-06-24] — homed in `claude-agents-reference`; re-check there first.
- Guards marked "charter intent" (empty-key fail-fast, the INV-6 streaming auto-switch —
  behavior homed in `fableopus-architecture-contract` — and cost ceiling enforcement) are
  UNIMPLEMENTED design intent as of 2026-07-07 — do not cite them as working behavior until
  tests exist per `fableopus-validation-and-qa`.

One-line re-verification commands (run from repo root):

```bash
uv run python -c "import pydantic, pydantic_settings; print(pydantic.__version__, pydantic_settings.__version__)"  # baseline 2.13.4 2.14.2
uv run python -c "from fableopus.settings import Settings; print(sorted(Settings.model_fields))"  # fails until settings.py exists (expected pre-code)
diff <(uv run python -c "from fableopus.settings import Settings; print('\n'.join(sorted(Settings.model_fields)))") <(grep -oE '^\| `[a-z_]+`' .claude/skills/fableopus-config-and-flags/SKILL.md | tr -d '`| ' | sort -u)  # empty = no drift
grep -rnE 'os\.(environ|getenv)' src/ --include='*.py' | grep -v 'settings\.py'  # empty = C4 holds
```
