#!/usr/bin/env python3
"""token_count.py -- exact Claude token count via client.messages.count_tokens.

Counts the text as a single user message for the given model. Token counts are
model-specific and the ONLY correct counter is the API endpoint -- local
tokenizers (tiktoken) undercount Claude by 15-20%+ [API-DOC].

Needs: ANTHROPIC_API_KEY in the environment AND the `anthropic` package
importable (inside the project: `uv run python ...`; see fableopus-build-and-env).
Without a key it prints usage instructions and exits 2 -- it never fakes a count.

Exit codes: 0 = count printed; 1 = API/network error; 2 = no key, SDK missing,
or bad usage.
"""
from __future__ import annotations

import argparse
import os
import sys

USAGE_HELP = """\
ANTHROPIC_API_KEY is not set -- cannot call client.messages.count_tokens,
and this script will not guess (local tokenizers undercount Claude by
15-20%+ [API-DOC]). No API call was made.

To get a real count:
  export ANTHROPIC_API_KEY=sk-ant-...   # never commit or log the key
  uv run python .claude/skills/fableopus-diagnostics-and-tooling/scripts/token_count.py \\
      --model claude-opus-4-8 --text "hello world"
  # or count a file:
  uv run python .../token_count.py --model claude-opus-4-8 path/to/prompt.txt
  # or stdin:
  cat prompt.txt | uv run python .../token_count.py -

Key handling and `uv run` setup: see the fableopus-build-and-env skill.
"""


def read_text(args: argparse.Namespace) -> str | None:
    if args.text is not None:
        return args.text
    if args.file == "-":
        return sys.stdin.read()
    if args.file:
        try:
            with open(args.file, encoding="utf-8") as f:
                return f.read()
        except OSError as e:
            print(f"error: cannot read {args.file}: {e}", file=sys.stderr)
            return None
    print("error: provide --text, a FILE path, or '-' for stdin", file=sys.stderr)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", help="file to count, or '-' for stdin")
    ap.add_argument("--text", help="literal text to count (instead of FILE)")
    ap.add_argument("--model", default="claude-opus-4-8", help="exact model ID (default: claude-opus-4-8)")
    args = ap.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(USAGE_HELP, file=sys.stderr)
        return 2

    text = read_text(args)
    if text is None:
        return 2

    try:
        import anthropic
    except ImportError:
        print(
            "error: the `anthropic` package is not importable by this interpreter.\n"
            "Run inside the project venv: uv run python <this script> ...\n"
            "(bootstrap: see the fableopus-build-and-env skill)",
            file=sys.stderr,
        )
        return 2

    try:
        client = anthropic.Anthropic()
        result = client.messages.count_tokens(
            model=args.model,
            messages=[{"role": "user", "content": text}],
        )
    except Exception as e:  # typed SDK errors all subclass Exception
        print(f"error: count_tokens call failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1

    print(result.input_tokens)
    return 0


if __name__ == "__main__":
    sys.exit(main())
