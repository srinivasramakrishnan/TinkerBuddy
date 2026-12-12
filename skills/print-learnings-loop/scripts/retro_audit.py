#!/usr/bin/env python3
"""Retrospective Chat Auditor for the Personal 3D-Print Skill Suite.

Scans recent Antigravity conversation transcripts in your 3D-printing workspace
to surface user corrections, print failures, friction turns, and missed
requirements that may not yet be captured in config/print_learnings.md — and
suggests which skills/rules should be sharpened.

Usage:
  python3 retro_audit.py [--days 14] [--limit 10]
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import time
from pathlib import Path

BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"

FRICTION_RE = re.compile(
    r"\b(print failed|failed|didn'?t fit|does not fit|doesn'?t fit|too tight|too loose|"
    r"too big|too small|won'?t fit|supports? (stuck|refuse|inside|bad)|stringing|bleed|"
    r"nozzle blocker|bent|mistake|missed|forgot|should have been|why is there|"
    r"why did you|error|frustrated|imperfections|reprint|not working|crashed)\b",
    re.IGNORECASE,
)


def scan_recent_chats(days: int, limit: int) -> list[dict]:
    if not BRAIN_DIR.exists():
        return []
    cutoff = time.time() - days * 86400
    findings: list[dict] = []

    for conv_dir in sorted(BRAIN_DIR.iterdir()):
        if not conv_dir.is_dir():
            continue
        tpath = conv_dir / ".system_generated" / "logs" / "transcript.jsonl"
        if not tpath.exists():
            continue
        try:
            mtime = tpath.stat().st_mtime
            if mtime < cutoff:
                continue
            txt = tpath.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        if "bambu" not in txt.lower() and ".3mf" not in txt.lower():
            continue

        flagged_turns: list[tuple[str, str]] = []
        first_topic = ""
        for line in txt.splitlines():
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("type") != "USER_INPUT":
                continue
            c = obj.get("content", "")
            m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", c, re.S)
            msg = (m.group(1) if m else c).strip()
            if not msg:
                continue
            clean = " ".join(msg.split())
            if not first_topic:
                first_topic = clean[:90]
            if FRICTION_RE.search(clean):
                ts = obj.get("created_at", "")[:16]
                flagged_turns.append((ts, clean[:220]))

        if flagged_turns:
            findings.append(
                {
                    "conv_id": conv_dir.name,
                    "date": datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d"),
                    "topic": first_topic,
                    "flagged_count": len(flagged_turns),
                    "turns": flagged_turns[:6],
                }
            )

    findings.sort(key=lambda x: (-x["flagged_count"], x["date"]))
    return findings[:limit]


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit recent 3d-prints chats for unlogged learnings.")
    parser.add_argument("--days", type=int, default=14, help="Lookback window in days (default 14)")
    parser.add_argument("--limit", type=int, default=8, help="Max conversations to show (default 8)")
    args = parser.parse_args()

    findings = scan_recent_chats(args.days, args.limit)
    print(f"=== 3D-Print Retro Audit (last {args.days} days) ===")
    if not findings:
        print("No high-friction 3D-printing conversations found in window.")
        return 0

    for f in findings:
        print(f"\n[{f['date']}] {f['conv_id']} ({f['flagged_count']} friction/correction turns)")
        print(f"  Topic: {f['topic']}")
        for ts, msg in f["turns"]:
            print(f"    - ({ts}) {msg}")

    print(
        "\nNext step: Compare flagged turns against config/print_learnings.md, log any missing "
        "lessons via log_learning.py add, and propose targeted edits to the affected skill/rule."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
