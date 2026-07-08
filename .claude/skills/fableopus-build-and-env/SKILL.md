---
name: fableopus-build-and-env
description: >-
  Load this when you need to bootstrap or recreate the fableopus1 Python environment from
  scratch, add/upgrade dependencies, run pytest or ruff, fix "command not found" / wrong-version
  tool errors, resolve proxy/TLS failures (403/407, certificate verify failed), or handle
  ANTHROPIC_API_KEY / .env setup. This is the single home for bootstrap commands, toolchain
  versions, and API-key hygiene. Do NOT load it for Claude API request semantics (see
  claude-agents-reference), for running the finished app (fableopus-run-and-operate), or for
  general config-axis design (fableopus-config-and-flags).
---

# fableopus-build-and-env: environment recreation runbook

Single home for: uv bootstrap procedure, toolchain versions, dependency policy, API-key
handling, and environment traps. Other skills cross-reference this one instead of repeating
commands.

**Status note [VERIFIED 2026-07-07]:** this repository is a
greenfield project with zero commits — it does NOT yet contain `pyproject.toml`, `src/`, or
`.venv`. Everything below is the *prescribed* procedure for this repo. The full sequence was
executed end-to-end in this container class (Claude Code remote container, Linux 6.18.5) on
2026-07-07 and every expected output shown here was observed. Nothing here is derived from
project history — there is none.

## 1. Toolchain table [VERIFIED 2026-07-07]

System-wide tools preinstalled in this container class:

| Tool | Version | Path | Check with |
|---|---|---|---|
| Python | 3.11.15 | `/usr/local/bin/python3` | `python3 --version` |
| uv | 0.8.17 | `/root/.local/bin/uv` | `uv --version` |
| pip (system) | 24.0 | dist-packages | `pip3 --version` |
| ruff (system) | 0.15.8 | on PATH | `ruff --version` |
| pytest (system) | 9.0.2 | on PATH | `pytest --version` |
| node + pnpm | node22 | `/opt/node22/bin` | `which node pnpm` |

Project-local versions resolved by the bootstrap below (these are what the project actually
uses — see trap T1):

| Package | Resolved version [VERIFIED 2026-07-07] |
|---|---|
| anthropic | 0.116.0 |
| pydantic | 2.13.4 |
| pydantic-settings | 2.14.2 |
| httpx | 0.28.1 |
| python-dotenv | 1.2.2 (pulled in by pydantic-settings) |
| pytest (dev) | 9.1.1 |
| ruff (dev) | 0.15.20 |

Versions are volatile. Re-resolve dates matter; see "Provenance and maintenance".

## 2. Bootstrap sequence (the prescribed procedure)

Run from the repo root. Total wall time under a minute
[VERIFIED 2026-07-07].

### Step 1 — initialize the package

```bash
uv init --package --name fableopus .
```

Expected output: `Initialized project 'fableopus' at <repo-root>`.

Creates [VERIFIED 2026-07-07, scratch run]:

| File | Content highlights |
|---|---|
| `pyproject.toml` | `name = "fableopus"`, `requires-python = ">=3.11"`, build backend `uv_build>=0.8.17,<0.9.0`, console script `fableopus = "fableopus:main"` |
| `.python-version` | `3.11` |
| `src/fableopus/__init__.py` | stub `main()` |
| `README.md` | stub |
| `.gitignore` | `__pycache__/`, `build/`, `dist/`, `.venv` — **NOT `.env`** (see §4) |

`uv init` inside an existing git repo does not re-init git [VERIFIED 2026-07-07]. Whether it
still writes `.gitignore` inside an existing repo was not separately verified — after running,
check the file exists and fix it per the §4 checklist regardless. Also edit the generated
`authors` field in `pyproject.toml` (uv fills it from local identity config).

### Step 2 — add runtime dependencies

```bash
uv add anthropic pydantic-settings
```

Expected output [VERIFIED 2026-07-07]: `Creating virtual environment at: .venv`, then
`Installed 19 packages`, including `anthropic==0.116.0`, `pydantic==2.13.4`,
`pydantic-settings==2.14.2`, `httpx==0.28.1`. Also writes `uv.lock` — commit it (via the
process in `fableopus-change-control`; this skill issues no git commands).

### Step 3 — add dev tools

```bash
uv add --dev pytest ruff
```

Expected output [VERIFIED 2026-07-07]: `Installed 7 packages`, including `pytest==9.1.1` and
`ruff==0.15.20` — note both are NEWER than the system-wide copies (trap T1).

### Step 4 — verify the environment

```bash
uv run pytest -q
uv run ruff check .
uv run python -c "import anthropic; print(anthropic.__version__)"
```

Expected outputs [VERIFIED 2026-07-07]:

| Command | Fresh init (no tests yet) | After a smoke test exists |
|---|---|---|
| `uv run pytest -q` | `no tests ran in 0.00s`, **exit code 5** | `1 passed in 0.01s`, exit 0 |
| `uv run ruff check .` | `All checks passed!`, exit 0 | same |
| import check | `0.116.0` | same |

Add a smoke test immediately so pytest exits 0 (exit 5 = "collected nothing" and will fail
naive CI gates):

```bash
mkdir -p tests
cat > tests/test_smoke.py <<'EOF'
from fableopus import main


def test_import() -> None:
    assert callable(main)
EOF
uv run pytest -q   # expect: 1 passed
```

Test conventions beyond this smoke test belong to `fableopus-validation-and-qa`.

## 3. Known traps

| # | Trap | Rule |
|---|---|---|
| T1 | **System-vs-project version skew.** Bare `ruff` is 0.15.8 and bare `pytest` is 9.0.2 (system), but the project pins ruff 0.15.20 and pytest 9.1.1 [VERIFIED 2026-07-07]. Bare invocations lint/test with the wrong tool and can't see project deps. | Inside the project, ALWAYS `uv run <tool>` — never bare `pytest`, `ruff`, or `python`. |
| T2 | **`.venv` is disposable and auto-created.** `uv add` creates it; if deleted, the next `uv run` silently recreates and reinstalls it from `uv.lock` (~seconds) [VERIFIED 2026-07-07]. | Never hand-edit `.venv`, never `pip install` into it, never commit it. `rm -rf .venv && uv run pytest -q` is a legitimate reset. |
| T3 | **Outbound HTTPS goes through a mandatory agent proxy.** `HTTPS_PROXY` points at a local proxy; the CA bundle is `/root/.ccr/ca-bundle.crt` and is pre-wired into `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `PIP_CERT`, `GIT_SSL_CAINFO` and friends [VERIFIED 2026-07-07]. `ANTHROPIC_BASE_URL` is preset to `https://api.anthropic.com`. | On TLS errors or 403/405/407: run `curl -sS "$HTTPS_PROXY/__agentproxy/status"` and read `/root/.ccr/README.md`. NEVER unset `HTTPS_PROXY` and NEVER disable TLS verification — fix the tool's CA config instead. |
| T4 | **pytest exit code 5 with zero tests** (see Step 4). | Keep at least the smoke test; treat exit 5 as a failure signal, not a pass. |
| T5 | **Generated `.gitignore` omits `.env`** [VERIFIED 2026-07-07] — a fresh bootstrap will happily stage your API key file. | Complete the §4 checklist before creating `.env`. |

## 4. API key discipline

### Resolution order

The `anthropic.Anthropic()` client resolves credentials in this order:

1. Explicit `api_key=` constructor argument — beats everything [VERIFIED 2026-07-07].
2. `ANTHROPIC_API_KEY` environment variable [VERIFIED 2026-07-07].
3. `ANTHROPIC_AUTH_TOKEN` env var, or an `ant auth login` profile [API-DOC, cache 2026-06-24;
   the profile fallback was not exercised in this container].

**Behavior when nothing resolves [VERIFIED 2026-07-07, anthropic 0.116.0]:** the constructor
does NOT raise. The failure surfaces at the first request as
`TypeError: Could not resolve authentication method. Expected one of api_key, auth_token, or
credentials to be set...`. Do not treat successful client construction as proof the key is
configured — verify with the one-liner below.

### `.env` + pydantic-settings pattern

Keep the key out of code and out of git: put it in an untracked `.env` and load it through
`pydantic-settings` (the project-wide settings convention lives in
`fableopus-config-and-flags`; this section covers only the key itself).

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    anthropic_api_key: str  # maps to ANTHROPIC_API_KEY in .env or the environment
```

Verified semantics [VERIFIED 2026-07-07]: values load from `.env` when the env var is unset,
and a real environment variable BEATS the `.env` value. So CI/production can override the
developer's local file without editing it.

### Non-negotiables checklist (charter rules, 2026-07-07 — not incident-derived)

- [ ] `.env` and `.env.*` are listed in `.gitignore` BEFORE any `.env` file is created.
      The uv-generated `.gitignore` does not include them (trap T5) — append:

```bash
printf '\n# Secrets\n.env\n.env.*\n' >> .gitignore
```

- [ ] `runs/` (run-artifact scratch output, `fableopus-run-and-operate` §2) is also missing
      from the uv-generated `.gitignore` — append it in the same edit
      [VERIFIED 2026-07-08: append + grep check executed in a scratch dir]:

```bash
printf '\n# Run artifacts (fableopus-run-and-operate)\nruns/\n' >> .gitignore
```

- [ ] Never write a key into `pyproject.toml`, source files, tests, fixtures, or skill files.
- [ ] Never echo a full key into logs or command output; print at most a prefix.
- [ ] Commit an `.env.example` with placeholder values instead of the real `.env`.
- [ ] Key configured? Verify without making a paid API call:

```bash
uv run python -c "import os; k=os.environ.get('ANTHROPIC_API_KEY',''); print('set:', bool(k), k[:7]+'...' if k else '')"
```

## 5. Dependency policy (charter rules, 2026-07-07 — not incident-derived)

| Rule | How |
|---|---|
| uv is the only package manager for this project | `uv add` / `uv add --dev` / `uv remove`. Never `pip install` (system pip 24.0 targets the wrong environment). |
| `uv.lock` is the source of truth for versions | Reproduce an environment with `uv sync`; never pin duplicates by hand in `pyproject.toml`. |
| Runtime vs dev split | Libraries the app imports → `uv add`; tools (pytest, ruff, linters) → `uv add --dev`. |
| New runtime dependencies are a reviewed change | Route through `fableopus-change-control`; dev-tool additions are lighter but still logged. |
| Version bumps carry a date | Record the resolved version and date (as this file does) so drift is detectable. |

## 6. When NOT to use this skill

| If you need... | Go to |
|---|---|
| Claude API request semantics — model IDs, thinking, streaming, tool use, caching, errors | `claude-agents-reference` |
| How to run the application/CLI, logging and artifact conventions, operating cost tracking | `fableopus-run-and-operate` |
| The settings/config system design, adding a config axis, flag catalog | `fableopus-config-and-flags` |
| Test conventions, evidence standards, golden artifacts | `fableopus-validation-and-qa` |
| Debugging a running agent (rate limits, tool loops, context overflow) | `fableopus-debugging-playbook` |
| Whether a change needs review, or amending this skill's rules | `fableopus-change-control` |

## Provenance and maintenance

Everything marked [VERIFIED 2026-07-07] was executed in this container class on 2026-07-07:
the toolchain versions in §1 by direct invocation; the full bootstrap of §2 end-to-end in a
scratch directory (outputs quoted verbatim); traps T1–T5 by direct observation (version
prints, `.venv` delete-and-recreate, proxy status endpoint, generated-`.gitignore`
inspection, pytest exit-code check); §4 key-resolution behavior via offline scripts against
anthropic 0.116.0 (no live API calls). [API-DOC] items come from the official Claude API
pack, cache date 2026-06-24. Charter rules are initial decisions, not lessons from incidents
— this repo has no history yet.

Re-verify anything that may have drifted:

```bash
python3 --version                       # expect Python 3.11.15
uv --version                            # expect uv 0.8.17
ruff --version && pytest --version      # SYSTEM tools: 0.15.8 / 9.0.2 (skew vs project is expected)
uv run ruff --version && uv run pytest --version   # PROJECT tools: 0.15.20 / 9.1.1
uv run python -c "import anthropic; print(anthropic.__version__)"   # expect 0.116.0
uv run python -c "import pydantic, pydantic_settings; print(pydantic.__version__, pydantic_settings.__version__)"  # 2.13.4 2.14.2
curl -sS "$HTTPS_PROXY/__agentproxy/status" | head -c 200          # proxy alive, caBundlePath /root/.ccr/ca-bundle.crt
grep -E '^\.env' .gitignore             # must list .env before any .env file exists
```

If a re-verification command disagrees with this file, update the affected table with a new
[VERIFIED <date>] stamp via the amendment process in `fableopus-change-control`.
