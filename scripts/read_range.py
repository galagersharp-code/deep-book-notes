#!/usr/bin/env python3
"""Print a chapter range in bounded slices for parallel deep-reading.

Designed for >1M-character books: one subagent claims ~50-60 chapters,
reads them in ~12000-char slices (never dump 20k+ chars at once), and writes
per-chapter notes to disk as it goes.

Usage:
    python read_range.py <extract_dir> <start_ch> <end_ch> [--slice 12000] [--from N]

    --from N   start printing from the Nth slice of this range (1-based),
               so an agent can resume without re-printing earlier slices.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser(description="Print a bounded slice of a chapter range.")
    p.add_argument("extract_dir", help="Directory produced by extract_book.py")
    p.add_argument("start", type=int, help="First chapter id (1-based, inclusive)")
    p.add_argument("end", type=int, help="Last chapter id (inclusive)")
    p.add_argument("--slice", type=int, default=12000, help="Max chars per printed slice")
    p.add_argument("--from", dest="from_slice", type=int, default=1, help="Slice number to start at")
    args = p.parse_args()

    out_dir = Path(args.extract_dir).expanduser()
    chapters = json.loads((out_dir / "chapters.json").read_text(encoding="utf-8"))
    full = (out_dir / "full_text.txt").read_text(encoding="utf-8")

    selected = [c for c in chapters if args.start <= c["id"] <= args.end]
    if not selected:
        print(f"no chapters in range {args.start}-{args.end}", file=sys.stderr)
        raise SystemExit(1)

    chunks: list[tuple[str, str]] = []  # (label, body)
    for ch in selected:
        body = full[ch["start"]: ch["end"]]
        label = f"ch{ch['id']:03d} | {ch['anchor']} | {ch['title']}"
        if len(body) <= args.slice:
            chunks.append((label, body))
            continue
        for j in range(0, len(body), args.slice):
            chunks.append((f"{label} [part {j // args.slice + 1}]", body[j: j + args.slice]))

    start_idx = args.from_slice - 1
    for i, (label, body) in enumerate(chunks[start_idx:], start=args.from_slice):
        print(f"\n===== SLICE {i}/{len(chunks)} :: {label} =====")
        print(body)
        print(f"===== END SLICE {i} =====\n")

    print(
        f"[read_range] chapters {args.start}-{args.end}: {len(selected)} chapters, "
        f"{len(chunks)} slices, showing from slice {args.from_slice}.",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
