#!/usr/bin/env python3
"""transcript_stats.py -- health report for one runs/<id>/transcript.jsonl.

Input : a transcript.jsonl in the fableopus-run-and-operate schema -- one JSON
        object per API message: {"ts", "role", "model", "stop_reason",
        "usage": {input_tokens, output_tokens, cache_creation_input_tokens,
        cache_read_input_tokens}, "request_id"}.
Output: message counts (by role / stop_reason / model), token sums, estimated
        cost (price table imported from cost_report.py, dated), cache hit
        ratio, and wall-time span from the ts fields.

stdlib only -- runs with plain python3, no venv needed.

Exit codes: 0 = clean; 1 = partial (malformed lines skipped, unpriced models,
or missing usage fields); 2 = bad usage (unreadable file / no valid lines).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cost_report import (  # noqa: E402  (single price-table copy for this skill)
    CACHE_WRITE_MULT_5M,
    DRIFT_WARNING,
    PRICES_DATE,
    TOKEN_FIELDS,
    cost_usd,
)


def parse_ts(value):
    """ISO-8601 'Z' timestamp -> datetime, or None."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("transcript", help="path to runs/<id>/transcript.jsonl")
    ap.add_argument(
        "--cache-write-mult",
        type=float,
        default=CACHE_WRITE_MULT_5M,
        help="cache-write price multiplier (default 1.25 = 5m TTL; 2.0 for 1h TTL)",
    )
    args = ap.parse_args()

    try:
        with open(args.transcript, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as e:
        print(f"error: cannot read {args.transcript}: {e}", file=sys.stderr)
        return 2

    msgs, bad = [], 0
    for line in lines:
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            if not isinstance(obj, dict):
                raise ValueError("not an object")
            msgs.append(obj)
        except (json.JSONDecodeError, ValueError):
            bad += 1
    if not msgs:
        print(f"error: no valid JSONL lines in {args.transcript}", file=sys.stderr)
        return 2

    roles = Counter(m.get("role", "(none)") for m in msgs)
    stops = Counter(
        m.get("stop_reason", "(none)") for m in msgs if m.get("role") == "assistant"
    )
    per_model: dict[str, dict] = {}
    missing_usage = 0
    timestamps = sorted(t for t in (parse_ts(m.get("ts")) for m in msgs) if t)

    for m in msgs:
        u = m.get("usage")
        if not isinstance(u, dict):
            missing_usage += 1
            continue
        model = m.get("model") or "(missing model)"
        agg = per_model.setdefault(model, {k: 0 for k in TOKEN_FIELDS} | {"requests": 0})
        agg["requests"] += 1
        for k in TOKEN_FIELDS:
            v = u.get(k, 0)
            agg[k] += v if isinstance(v, int) else 0

    grand = {k: sum(m[k] for m in per_model.values()) for k in TOKEN_FIELDS}
    total_prompt = (
        grand["input_tokens"]
        + grand["cache_creation_input_tokens"]
        + grand["cache_read_input_tokens"]
    )

    print(f"transcript: {args.transcript}")
    print(f"messages  : {len(msgs)} valid ({bad} malformed skipped)")
    print(f"by role   : {dict(roles)}")
    print(f"stop_reason (assistant msgs): {dict(stops)}")
    if timestamps:
        span = (timestamps[-1] - timestamps[0]).total_seconds()
        print(f"wall span : {span:.1f}s (first ts -> last ts; NOT per-request latency)")
    print()
    print("token sums (usage-bearing lines):")
    for k in TOKEN_FIELDS:
        print(f"  {k:<30}{grand[k]:>12}")
    print(f"  {'total_prompt_tokens':<30}{total_prompt:>12}   (= input + cache_creation + cache_read)")
    print()

    if total_prompt:
        ratio = grand["cache_read_input_tokens"] / total_prompt
        print(f"cache hit ratio: {ratio:.3f}   (cache_read / total_prompt)")
    else:
        print("cache hit ratio: n/a (no prompt tokens)")

    total_cost, unpriced = 0.0, []
    for model, agg in sorted(per_model.items()):
        c = cost_usd(model, agg, args.cache_write_mult)
        if c is None:
            unpriced.append(model)
            print(f"cost[{model}]: UNPRICED ({agg['requests']} reqs)")
        else:
            total_cost += c
            print(f"cost[{model}]: ${c:.6f} ({agg['requests']} reqs)")
    print(f"estimated_cost_usd (priced only): {total_cost:.6f}   [prices dated {PRICES_DATE}]")
    print(DRIFT_WARNING)

    partial = False
    if unpriced:
        partial = True
        print(f"warning: unpriced models excluded from cost: {', '.join(unpriced)}", file=sys.stderr)
    if bad or missing_usage:
        partial = True
        print(
            f"warning: {bad} malformed line(s); {missing_usage} line(s) without a usage dict",
            file=sys.stderr,
        )
    return 1 if partial else 0


if __name__ == "__main__":
    sys.exit(main())
