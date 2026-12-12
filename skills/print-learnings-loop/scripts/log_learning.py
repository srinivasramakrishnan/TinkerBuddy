#!/usr/bin/env python3
"""CLI helper to query, digest, and append structured learnings in config/print_learnings.md.

Usage:
  python3 log_learning.py list
  python3 log_learning.py query --tags x2d,supports
  python3 log_learning.py digest [--tags cad,x2d] [--limit 8]
  python3 log_learning.py add \
      --title "Short summary of what went wrong or worked" \
      --project "project-folder-name" \
      --tags "x2d,slicing,supports" \
      --what "What happened during printing/slicing/design" \
      --cause "Root cause" \
      --rule "Concrete prevention rule for future prints" \
      --target "x2d-print-planner"
"""

from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path


def resolve_learnings_path(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    candidates = [
        Path.cwd() / "config" / "print_learnings.md",
        Path(__file__).resolve().parents[4] / "config" / "print_learnings.md",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


ENTRY_RE = re.compile(
    r"^###\s+(L-\d+)\s*\|\s*(.+?)\n(.*?)(?=^###\s+L-\d+\s*\||\Z)",
    re.MULTILINE | re.DOTALL,
)


def parse_entries(text: str) -> list[dict]:
    entries: list[dict] = []
    for m in ENTRY_RE.finditer(text):
        lid = m.group(1).strip()
        title = m.group(2).strip()
        body = m.group(3)

        def grab(field: str) -> str:
            fm = re.search(rf"^\-\s*\*\*{re.escape(field)}\*\*:\s*(.+)$", body, re.MULTILINE)
            return fm.group(1).strip() if fm else ""

        raw_tags = grab("Tags")
        tags = [t.strip(" `").lower() for t in raw_tags.split(",") if t.strip(" `")]
        entries.append(
            {
                "id": lid,
                "num": int(lid.split("-")[1]),
                "title": title,
                "date": grab("Date"),
                "project": grab("Project"),
                "tags": tags,
                "what": grab("What Happened"),
                "cause": grab("Root Cause"),
                "rule": grab("Prevention Rule"),
                "target": grab("Target Skill/Rule"),
            }
        )
    return entries


def cmd_list(path: Path) -> int:
    if not path.exists():
        print(f"Learnings file not found: {path}", file=sys.stderr)
        return 1
    entries = parse_entries(path.read_text(encoding="utf-8"))
    print(f"Total learnings in {path}: {len(entries)}")
    for e in entries:
        tags = ", ".join(e["tags"])
        print(f"  {e['id']} | {e['title']}  [{tags}]")
    return 0


def cmd_query(path: Path, tags_csv: str, keyword: str | None) -> int:
    if not path.exists():
        print(f"Learnings file not found: {path}", file=sys.stderr)
        return 1
    entries = parse_entries(path.read_text(encoding="utf-8"))
    want_tags = {t.strip().lower() for t in tags_csv.split(",") if t.strip()} if tags_csv else set()
    kw = (keyword or "").strip().lower()

    matched = []
    for e in entries:
        tag_ok = not want_tags or bool(want_tags.intersection(e["tags"]))
        kw_ok = not kw or kw in (
            f"{e['title']} {e['what']} {e['cause']} {e['rule']} {e['project']}".lower()
        )
        if tag_ok and kw_ok:
            matched.append(e)

    if not matched:
        print("No matching learnings found.")
        return 0

    for e in matched:
        print(f"{e['id']} | {e['title']} ({e['project']})")
        print(f"  Rule  : {e['rule']}")
        print(f"  Target: {e['target']}")
        print()
    return 0


def cmd_digest(path: Path, tags_csv: str, limit: int) -> int:
    if not path.exists():
        return 0
    entries = parse_entries(path.read_text(encoding="utf-8"))
    want_tags = {t.strip().lower() for t in tags_csv.split(",") if t.strip()} if tags_csv else set()
    if want_tags:
        scored = []
        for e in entries:
            overlap = len(want_tags.intersection(e["tags"]))
            if overlap > 0:
                scored.append((overlap, e["num"], e))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        chosen = [x[2] for x in scored[:limit]]
    else:
        chosen = entries[-limit:]

    for e in chosen:
        rule_short = e["rule"]
        if len(rule_short) > 160:
            rule_short = rule_short[:157] + "..."
        print(f"- {e['id']} ({e['title']}): {rule_short}")
    return 0


def cmd_add(path: Path, args: argparse.Namespace) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        entries = parse_entries(text)
    else:
        text = "# Personal 3D Print Learnings Log — Bambu Lab X2D Studio\n\n---\n\n## Learnings Ledger\n"
        entries = []

    # Deduplicate by normalized title
    norm_new = re.sub(r"\W+", " ", args.title.lower()).strip()
    for e in entries:
        norm_old = re.sub(r"\W+", " ", e["title"].lower()).strip()
        if norm_old == norm_new:
            print(f"Duplicate learning already exists: {e['id']} | {e['title']}")
            return 0

    next_num = max((e["num"] for e in entries), default=0) + 1
    lid = f"L-{next_num:03d}"
    today = args.date or datetime.date.today().isoformat()
    tags_formatted = ", ".join(
        f"`{t.strip().lower()}`" for t in args.tags.split(",") if t.strip()
    )

    block = (
        f"\n### {lid} | {args.title.strip()}\n"
        f"- **Date**: {today}\n"
        f"- **Project**: `{args.project.strip()}`\n"
        f"- **Tags**: {tags_formatted}\n"
        f"- **What Happened**: {args.what.strip()}\n"
        f"- **Root Cause**: {args.cause.strip()}\n"
        f"- **Prevention Rule**: {args.rule.strip()}\n"
        f"- **Target Skill/Rule**: {args.target.strip()}\n"
    )

    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text + block, encoding="utf-8")
    print(f"Logged {lid} | {args.title.strip()} -> {path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage personal 3D print learnings log.")
    parser.add_argument("--file", help="Path to print_learnings.md")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List all learnings")

    pq = sub.add_parser("query", help="Query learnings by tag or keyword")
    pq.add_argument("--tags", default="", help="Comma-separated tags")
    pq.add_argument("--keyword", default="", help="Substring search")

    pd = sub.add_parser("digest", help="Print compact one-line digest of relevant learnings")
    pd.add_argument("--tags", default="", help="Comma-separated tags")
    pd.add_argument("--limit", type=int, default=8, help="Max items")

    pa = sub.add_parser("add", help="Append a new structured learning")
    pa.add_argument("--title", required=True)
    pa.add_argument("--project", required=True)
    pa.add_argument("--tags", required=True, help="Comma-separated tags (e.g. x2d,supports,cad)")
    pa.add_argument("--what", required=True, help="What happened")
    pa.add_argument("--cause", required=True, help="Root cause")
    pa.add_argument("--rule", required=True, help="Concrete prevention rule")
    pa.add_argument("--target", required=True, help="Target skill or rule to sharpen")
    pa.add_argument("--date", default="", help="YYYY-MM-DD (defaults to today)")

    args = parser.parse_args()
    path = resolve_learnings_path(args.file)

    if args.cmd == "list":
        return cmd_list(path)
    if args.cmd == "query":
        return cmd_query(path, args.tags, args.keyword)
    if args.cmd == "digest":
        return cmd_digest(path, args.tags, args.limit)
    if args.cmd == "add":
        return cmd_add(path, args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
