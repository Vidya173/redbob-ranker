#!/usr/bin/env python3
"""Redrob Hackathon ranker — entrypoint.

Pipeline:
    Stage 1  coarse_filter   100K -> ~5K          (cheap keyword + title check)
    Stage 2  fit_score       per-shortlist        (5 weighted components)
    Stage 3  behavioral      multiplicative mod   (honeypot defense)
    Stage 4  finalize        top 100 + reasoning  (+ monotonic scores)

Reproduce command:
    python rank.py --candidates ../candidates.jsonl --out ../submission.csv

The pipeline is CPU-only, no network, ~seconds on a laptop.
"""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import sys
import time
from pathlib import Path
from typing import Iterator

from behavioral import behavioral_score
from features import coarse_score, fit_score
from reasoning import summarize

SHORTLIST_SIZE_DEFAULT = 5000
TOP_K = 100


# ---------------------------------------------------------------------------
# I/O — handles both .jsonl and .json (list) inputs
# ---------------------------------------------------------------------------
def iter_candidates(path: Path) -> Iterator[dict]:
    """Yield candidate dicts from .jsonl or .json (list) files."""
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                yield json.loads(line)
    elif suffix == ".json":
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(f"{path} must contain a JSON array of candidates.")
        for c in data:
            yield c
    else:
        raise ValueError(f"Unsupported candidates file: {path.suffix}")


# ---------------------------------------------------------------------------
# Stage 1 — coarse filter
# ---------------------------------------------------------------------------
def coarse_filter(candidates: Iterator[dict],
                  shortlist_size: int) -> list[dict]:
    """Stream every candidate, keep the top `shortlist_size` by coarse_score."""
    # min-heap of (coarse, idx, candidate). idx breaks ties deterministically.
    heap: list[tuple[float, int, dict]] = []
    for i, c in enumerate(candidates):
        s = coarse_score(c)
        if len(heap) < shortlist_size:
            heapq.heappush(heap, (s, i, c))
        elif s > heap[0][0]:
            heapq.heapreplace(heap, (s, i, c))
    # Sort descending so downstream sees best-first (not required, just neat)
    return [entry[2] for entry in sorted(heap, key=lambda x: -x[0])]


# ---------------------------------------------------------------------------
# Stages 2 + 3 — fit + behavioral
# ---------------------------------------------------------------------------
def score_shortlist(shortlist: list[dict]) -> list[dict]:
    """Apply fit_score + behavioral multiplier; attach `_score`, `_components`,
    `_flags` to each candidate. Returns the same list."""
    for c in shortlist:
        fit, components = fit_score(c)
        b_mult, flags = behavioral_score(c.get("redrob_signals") or {})
        c["_fit"] = fit
        c["_b_mult"] = b_mult
        c["_score"] = fit * b_mult
        c["_components"] = components
        c["_flags"] = flags
    return shortlist


# ---------------------------------------------------------------------------
# Stage 4 — pick top K + monotonic score adjustment + reasoning
# ---------------------------------------------------------------------------
def _monotonize(scores: list[float]) -> list[float]:
    """Force non-increasing scores by carrying the running min downward.

    Ties (from before adjustment) survive as ties; the validator allows ties
    as long as candidate_id is ascending within the tie group, which we handle
    in the sort key below.
    """
    out: list[float] = []
    running = float("inf")
    for s in scores:
        if s > running:
            s = running
        out.append(s)
        running = s
    return out


def finalize(scored: list[dict], top_k: int = TOP_K) -> list[dict]:
    # Sort by score desc, tie-break by candidate_id asc (matches validator).
    scored.sort(key=lambda c: (-c["_score"], c["candidate_id"]))
    top = scored[:top_k]

    # Round scores to 4 decimals, then enforce monotonic non-increasing.
    # Monotonization clamps higher scores down to match the row above, which
    # can create new ties — so re-sort within each tie group by candidate_id
    # ascending to satisfy the validator's tie-break rule.
    raw_scores = [round(c["_score"], 4) for c in top]
    mono = _monotonize(raw_scores)
    paired = list(zip(top, mono))
    paired.sort(key=lambda x: (-x[1], x[0]["candidate_id"]))

    rows: list[dict] = []
    for rank, (c, score) in enumerate(paired, start=1):
        reasoning_text = summarize(c, c["_components"], c["_flags"])
        rows.append({
            "candidate_id": c["candidate_id"],
            "rank": rank,
            "score": f"{score:.4f}",
            "reasoning": reasoning_text,
        })
    return rows


def write_csv(rows: list[dict], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["candidate_id", "rank", "score", "reasoning"]
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--candidates", type=Path, required=True,
                   help="Path to candidates.jsonl (or sample_candidates.json)")
    p.add_argument("--out", type=Path, required=True,
                   help="Path to write submission.csv")
    p.add_argument("--shortlist-size", type=int, default=SHORTLIST_SIZE_DEFAULT,
                   help=f"Stage-1 shortlist size (default {SHORTLIST_SIZE_DEFAULT})")
    p.add_argument("--top-k", type=int, default=TOP_K,
                   help=f"Final ranked count (default {TOP_K})")
    p.add_argument("--quiet", action="store_true", help="Suppress timing logs")
    args = p.parse_args(argv)

    def log(msg: str) -> None:
        if not args.quiet:
            print(msg, file=sys.stderr)

    t0 = time.perf_counter()

    log(f"[1/4] coarse_filter — streaming {args.candidates}")
    shortlist_size = max(args.top_k, args.shortlist_size)
    shortlist = coarse_filter(iter_candidates(args.candidates), shortlist_size)
    t1 = time.perf_counter()
    log(f"      shortlisted {len(shortlist)} in {t1 - t0:.1f}s")

    log("[2/4] fit_score + [3/4] behavioral on shortlist")
    score_shortlist(shortlist)
    t2 = time.perf_counter()
    log(f"      scored {len(shortlist)} in {t2 - t1:.1f}s")

    log(f"[4/4] finalize top {args.top_k} -> {args.out}")
    rows = finalize(shortlist, top_k=args.top_k)
    write_csv(rows, args.out)
    t3 = time.perf_counter()
    log(f"      total {t3 - t0:.1f}s")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
