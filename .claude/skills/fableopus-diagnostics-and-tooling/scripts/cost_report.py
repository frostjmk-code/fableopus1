#!/usr/bin/env python3
"""cost_report.py -- per-model and total Claude API cost from a usage file.

Input : a JSON array or JSONL file of usage objects. Each object is either
        flat  {"model": ..., "input_tokens": ..., "output_tokens": ...,
               "cache_creation_input_tokens": ..., "cache_read_input_tokens": ...}
        or a transcript-style line with a nested "usage" dict and a top-level
        "model" field (the runs/<id>/transcript.jsonl schema; see the
        fableopus-run-and-operate skill).
Output: per-model token totals + cost, then a grand total, on stdout.

stdlib only -- runs with plain python3, no venv needed.

Exit codes: 0 = all records priced; 1 = partial (unknown models and/or
malformed lines were skipped -- totals are a LOWER BOUND); 2 = bad usage
(missing/unreadable file, no valid records).
"""
from __future__ import annotations

import argparse
import json
import sys

# ---------------------------------------------------------------------------
# Price table -- USD per 1M tokens, (input, output).
# HARDCODED COPY dated 2026-06-24 [API-DOC]. The single home for prices in
# this repo is the claude-agents-reference skill; if prices drift, update
# that skill first, then this dict (via fableopus-change-control).
# ---------------------------------------------------------------------------
PRICES_DATE = "2026-06-24"
PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-4-8": (5.00, 25.00),
    "claude-sonnet-5": (3.00, 15.00),  # intro $2/$10 through 2026-08-31 not applied
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-fable-5": (10.00, 50.00),
}
CACHE_READ_MULT = 0.10        # cache read = 0.1x input price [API-DOC]
CACHE_WRITE_MULT_5M = 1.25    # 5-minute-TTL cache write [API-DOC]
CACHE_WRITE_MULT_1H = 2.00    # 1-hour-TTL cache write   [API-DOC]

TOKEN_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)

DRIFT_WARNING = (
    f"WARNING: prices hardcoded from the [API-DOC] pack dated {PRICES_DATE}. "
    "Prices drift -- verify against the claude-agents-reference skill (repo "
    "single home) before using these numbers for budgeting or billing."
)


def normalize(rec: dict) -> dict | None:
    """Flatten a record to {model, <4 token fields>}. None if unusable."""
    if not isinstance(rec, dict):
        return None
    usage = rec.get("usage") if isinstance(rec.get("usage"), dict) else rec
    out = {k: usage.get(k, 0) for k in TOKEN_FIELDS}
    if not all(isinstance(out[k], int) and out[k] >= 0 for k in TOKEN_FIELDS):
        return None
    if all(out[k] == 0 for k in TOKEN_FIELDS):
        return None  # nothing to price (e.g. a user-role transcript line)
    out["model"] = rec.get("model")
    return out


def load_records(path: str) -> tuple[list[dict], int]:
    """Return (normalized records, malformed count). Accepts JSON array or JSONL."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    stripped = text.lstrip()
    raw: list = []
    bad = 0
    if stripped.startswith("["):
        raw = json.loads(text)  # JSON array form
    else:
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                raw.append(json.loads(line))
            except json.JSONDecodeError:
                bad += 1
    records = []
    for r in raw:
        n = normalize(r)
        if n is None:
            bad += 1
        else:
            records.append(n)
    return records, bad


def cost_usd(model: str, t: dict, write_mult: float) -> float | None:
    """Cost formula from fableopus-run-and-operate section 4. None if unpriced."""
    if model not in PRICES:
        return None
    p_in, p_out = PRICES[model]
    return (
        t["input_tokens"] * p_in
        + t["cache_creation_input_tokens"] * p_in * write_mult
        + t["cache_read_input_tokens"] * p_in * CACHE_READ_MULT
        + t["output_tokens"] * p_out
    ) / 1_000_000


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("usage_file", help="JSON array or JSONL file of usage objects")
    ap.add_argument(
        "--default-model",
        help="model ID assumed for records missing a 'model' field",
    )
    ap.add_argument(
        "--cache-write-mult",
        type=float,
        default=CACHE_WRITE_MULT_5M,
        help=f"cache-write price multiplier (default {CACHE_WRITE_MULT_5M} = 5m TTL; "
        f"use {CACHE_WRITE_MULT_1H} for 1h TTL)",
    )
    args = ap.parse_args()

    try:
        records, bad = load_records(args.usage_file)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: cannot read {args.usage_file}: {e}", file=sys.stderr)
        return 2
    if not records:
        print(f"error: no valid usage records in {args.usage_file}", file=sys.stderr)
        return 2

    per_model: dict[str, dict] = {}
    for r in records:
        model = r["model"] or args.default_model or "(missing model)"
        m = per_model.setdefault(model, {k: 0 for k in TOKEN_FIELDS} | {"requests": 0})
        m["requests"] += 1
        for k in TOKEN_FIELDS:
            m[k] += r[k]

    print(DRIFT_WARNING)
    print()
    hdr = f"{'model':<22}{'reqs':>6}{'input':>10}{'cache_w':>10}{'cache_r':>10}{'output':>10}{'cost_usd':>12}"
    print(hdr)
    print("-" * len(hdr))
    total_cost, unpriced = 0.0, []
    for model in sorted(per_model):
        m = per_model[model]
        c = cost_usd(model, m, args.cache_write_mult)
        cell = f"{c:>12.6f}" if c is not None else f"{'UNPRICED':>12}"
        if c is not None:
            total_cost += c
        else:
            unpriced.append(model)
        print(
            f"{model:<22}{m['requests']:>6}{m['input_tokens']:>10}"
            f"{m['cache_creation_input_tokens']:>10}{m['cache_read_input_tokens']:>10}"
            f"{m['output_tokens']:>10}{cell}"
        )
    print("-" * len(hdr))
    print(f"{'TOTAL (priced only)':<68}{total_cost:>12.6f}")

    partial = False
    if unpriced:
        partial = True
        print(
            f"warning: no {PRICES_DATE} price for: {', '.join(unpriced)} -- "
            "excluded from TOTAL (total is a lower bound). Add prices from "
            "claude-agents-reference.",
            file=sys.stderr,
        )
    if bad:
        partial = True
        print(f"warning: skipped {bad} malformed/empty-usage record(s)", file=sys.stderr)
    return 1 if partial else 0


if __name__ == "__main__":
    sys.exit(main())
