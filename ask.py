#!/usr/bin/env python3
"""Ask the combat-flow vault without writing Cypher.

  python3 ask.py cold
  python3 ask.py line jab rear-naked-choke
  python3 ask.py translate osoto-gari
  python3 ask.py from closed-guard

Names accept a key (osoto-gari) or a title (Osoto Gari). Stdlib only.
The relate CLI on PATH does the query.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "vault"
RELATE = (
    os.environ.get("RELATE_BIN")
    or shutil.which("relate")
    or str(Path.home() / ".local" / "bin" / "relate")
)


def rows(statement: str, **params: str) -> list[dict]:
    cmd = [
        RELATE,
        "--snapshot-format",
        "markdown",
        "--markdown-body-properties",
        "text",
        "--database",
        str(DB),
        "--mode",
        "jsonl",
        "--max-rows",
        "0",
    ]
    for key, value in params.items():
        cmd.extend(["--param", f"{key}={value}"])
    cmd.append(statement)
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip()
        raise SystemExit(err or f"relate exited {proc.returncode}")
    found = []
    for line in proc.stdout.splitlines():
        if not line.startswith("{"):
            continue
        obj = json.loads(line)
        if "error" in obj:
            message = obj["error"]
            if isinstance(message, dict):
                message = message.get("message", line)
            raise SystemExit(str(message))
        if "rowCap" in obj:
            continue
        found.append(obj)
    return found


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


def resolve(name: str, label: str) -> tuple[str, str]:
    found = rows(
        f"""
        MATCH (n:{label})
        WHERE n.key = $q OR n.key = $slug OR toLower(n.title) = toLower($q)
        RETURN n.key AS key, n.title AS title
        ORDER BY key
        LIMIT 2
        """,
        q=name.strip(),
        slug=slug(name),
    )
    if len(found) == 1:
        return found[0]["key"], found[0]["title"]
    if len(found) > 1:
        keys = ", ".join(row["key"] for row in found)
        raise SystemExit(f"{name!r} matches more than one {label.lower()}: {keys}")
    hint = ""
    bit = slug(name)
    if len(bit) >= 3:
        near = rows(
            f"""
            MATCH (n:{label})
            WHERE n.key CONTAINS $bit OR toLower(n.title) CONTAINS $raw
            RETURN n.key AS key, n.title AS title
            ORDER BY key
            LIMIT 6
            """,
            bit=bit,
            raw=name.strip().lower(),
        )
        if near:
            hint = " Nearby: " + ", ".join(
                f"{row['title']} ({row['key']})" for row in near
            )
    raise SystemExit(f"No {label.lower()} called {name!r}.{hint}")


def cmd_cold() -> None:
    found = rows(
        """
        MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'})
        UNWIND nodes(p) AS step
        WITH step
        WHERE step:Movement
          AND NOT EXISTS { MATCH (:Profile {key:'caleb-signature'})-[:PRACTICES]->(step) }
          AND NOT EXISTS { MATCH (:RepBurn)-[:OF_MOVEMENT]->(step) }
        RETURN step.title AS title
        ORDER BY title
        """
    )
    print(f"{len(found)} still cold on jab → rear naked choke")
    print("(not on the signature profile, and no burn logged):")
    for row in found:
        print(f"  {row['title']}")
    if any(str(row["title"]).startswith("Collar Tie") for row in found):
        print(
            "Collar tie is one of these. Copy demo/burn-collar-tie.md into vault/RepBurn/ and run this again."
        )


def cmd_line(start: str, end: str) -> None:
    start_key, start_title = resolve(start, "Movement")
    end_key, end_title = resolve(end, "Movement")
    found = rows(
        """
        MATCH p = ALL SHORTEST (a:Movement {key:$start})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(b:Movement {key:$end})
        RETURN [n IN nodes(p) | n.title] AS line
        """,
        start=start_key,
        end=end_key,
    )
    seen: list[str] = []
    for row in found:
        line = row.get("line") or []
        if not line:
            continue
        text = " → ".join(line)
        if text not in seen:
            seen.append(text)
    if not seen:
        raise SystemExit(
            f"No drill line from {start_title} to {end_title} within 10 steps."
        )
    for text in seen:
        print(text)


def cmd_translate(name: str) -> None:
    key, title = resolve(name, "Movement")
    found = rows(
        """
        MATCH (a:Movement {key:$key})-[:TRANSLATES_TO]->(b:Movement)
        OPTIONAL MATCH (b)-[:IN_ART]->(art:Art)
        RETURN b.title AS other, collect(DISTINCT art.title) AS arts
        ORDER BY other
        """,
        key=key,
    )
    if not found:
        print(f"{title} has no translation in the vault.")
        return
    print(f"{title} is the same mechanic under another name:")
    for row in found:
        arts = [art for art in (row.get("arts") or []) if art]
        suffix = f" ({', '.join(arts)})" if arts else ""
        print(f"  {row['other']}{suffix}")


def cmd_from(name: str) -> None:
    key, title = resolve(name, "Position")
    found = rows(
        """
        MATCH (m:Movement)-[:OPENS_FROM]->(p:Position {key:$key})
        OPTIONAL MATCH (m)-[:LEADS_TO]->(to:Position)
        RETURN m.title AS movement, m.role AS role, collect(DISTINCT to.title) AS lands
        ORDER BY movement
        """,
        key=key,
    )
    print(f"From {title}:")
    if not found:
        print("  nothing in the vault opens from here.")
        return
    for row in found:
        lands = [place for place in (row.get("lands") or []) if place]
        role = row.get("role") or "movement"
        if not lands:
            where = ""
        elif lands == [title]:
            where = ", stays here"
        else:
            where = ", lands in " + " or ".join(lands)
        print(f"  {row['movement']} — {role}{where}")


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="ask.py",
        description="Ask the combat-flow vault without writing Cypher.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("cold", help="unburned steps on jab → rear naked choke")
    line = sub.add_parser("line", help="shortest drill line between two movements")
    line.add_argument("start")
    line.add_argument("end")
    translate = sub.add_parser("translate", help="same mechanic, other art's name")
    translate.add_argument("movement")
    from_pos = sub.add_parser("from", help="what you can play from a position")
    from_pos.add_argument("position")
    args = parser.parse_args(argv)
    if args.cmd == "cold":
        cmd_cold()
    elif args.cmd == "line":
        cmd_line(args.start, args.end)
    elif args.cmd == "translate":
        cmd_translate(args.movement)
    else:
        cmd_from(args.position)


if __name__ == "__main__":
    main(sys.argv[1:])
