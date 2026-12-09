#!/usr/bin/env python3
"""Compounding class-log CLI: record a live sparring/class Sighting as Relate-native markdown
and immediately verify the before -> after graph count in Relate.

Usage:
  python3 log_class.py --move omoplata --from closed-guard --game bjj-gi --note "Hit from overhook"
  python3 log_class.py --move omoplata --from closed-guard --game bjj-gi --note "Demo" --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "vault"
SIGHTING_DIR = DB / "Sighting"
RELATE = shutil.which("relate") or str(Path.home() / ".local" / "bin" / "relate")


def query_count(move_key: str) -> int:
    proc = subprocess.run(
        [
            RELATE,
            "--snapshot-format",
            "markdown",
            "--markdown-body-properties",
            "text",
            "--database",
            str(DB),
            "--mode",
            "jsonl",
            f"MATCH (s:Sighting)-[:OF_MOVE]->(m:Movement {{key:'{move_key}'}}) RETURN count(s) AS n",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    for line in proc.stdout.splitlines():
        if line.startswith("{"):
            obj = json.loads(line)
            if "n" in obj:
                return int(obj["n"])
    return 0


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "note"


def main() -> int:
    parser = argparse.ArgumentParser(description="Append a Relate-native Sighting note and verify graph growth.")
    parser.add_argument("--move", required=True, help="Movement key (e.g. omoplata, jab, rear-naked-choke)")
    parser.add_argument("--from", dest="from_pos", required=True, help="Position key (e.g. closed-guard, standing)")
    parser.add_argument("--game", default="bjj-gi", help="Game key (e.g. bjj-gi, wrestling-scramble, mma)")
    parser.add_argument("--kind", default="class", choices=["class", "sparring", "stated", "social"])
    parser.add_argument("--note", required=True, help="Short observation from class or rolling")
    parser.add_argument("--dry-run", action="store_true", help="Print markdown without writing to vault/")
    args = parser.parse_args()

    before = query_count(args.move)
    today = date.today().isoformat()
    key = f"class-{today}-{slugify(args.move)}-{slugify(args.from_pos)}"
    out_file = SIGHTING_DIR / f"{key}.md"
    content = (
        "---\n"
        "type: Sighting\n"
        f"title: {args.move} from {args.from_pos} ({today})\n"
        f"key: {key}\n"
        f"kind: {args.kind}\n"
        f"source: class-log {today}\n"
        "OF_MOVE:\n"
        f'  - "[[Movement/{args.move}]]"\n'
        "FROM_POSITION:\n"
        f'  - "[[Position/{args.from_pos}]]"\n'
        "IN_GAME:\n"
        f'  - "[[Game/{args.game}]]"\n'
        "---\n\n"
        f"{args.note.strip()}\n"
    )

    if args.dry_run:
        print(f"[dry-run] Current Sightings for {args.move!r}: {before}")
        print(f"[dry-run] Would write {out_file.relative_to(ROOT)}:\n")
        print(content)
        return 0

    SIGHTING_DIR.mkdir(parents=True, exist_ok=True)
    out_file.write_text(content, encoding="utf-8")
    after = query_count(args.move)
    print(f"Wrote {out_file.relative_to(ROOT)}")
    print(f"Sightings for {args.move!r}: {before} -> {after} (compounded live in Relate)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
