#!/usr/bin/env python3
"""Coach & student drill-plan generator powered directly by Relate Cypher queries.

Usage:
  python3 drill_plan.py --art bjj --from closed-guard
  python3 drill_plan.py --art boxing --from standing --to rear-naked-choke
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "vault"
RELATE = shutil.which("relate") or str(Path.home() / ".local" / "bin" / "relate")


def query(cypher: str) -> list[dict]:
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
            "--max-rows",
            "0",
            cypher,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    rows: list[dict] = []
    for line in proc.stdout.splitlines():
        if line.startswith("{"):
            obj = json.loads(line)
            if "error" not in obj and "rowCap" not in obj:
                rows.append(obj)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a coach/student drill plan from the Combat Flow Relate vault.")
    parser.add_argument("--art", default="bjj", help="Art key (e.g. bjj, boxing, judo, wrestling, muay-thai)")
    parser.add_argument("--from", dest="start_pos", default="closed-guard", help="Starting position key (e.g. standing, closed-guard, half-guard)")
    parser.add_argument("--to", dest="target_move", default="rear-naked-choke", help="Target finish movement key")
    args = parser.parse_args()

    art_rows = query(f"MATCH (a:Art {{key:'{args.art}'}}) RETURN a.title AS title")
    pos_rows = query(f"MATCH (p:Position {{key:'{args.start_pos}'}}) RETURN p.title AS title, p.control AS control")
    if not art_rows:
        print(f"error: unknown art key {args.art!r}", file=sys.stderr)
        return 1
    if not pos_rows:
        print(f"error: unknown position key {args.start_pos!r}", file=sys.stderr)
        return 1

    art_title = art_rows[0]["title"]
    pos_title = pos_rows[0]["title"]
    print(f"Drill Plan: {art_title} from {pos_title} ({pos_rows[0]['control']})")
    print("=" * 64)

    moves = query(
        f"MATCH (m:Movement)-[:IN_ART]->(a:Art {{key:'{args.art}'}}), "
        f"(m)-[:OPENS_FROM]->(p:Position {{key:'{args.start_pos}'}}) "
        f"OPTIONAL MATCH (m)-[:LEADS_TO]->(dst:Position) "
        f"RETURN m.title AS move, m.role AS role, collect(DISTINCT dst.title) AS leads_to "
        f"ORDER BY move"
    )
    print(f"\n1. Legal moves from {pos_title} ({len(moves)}):")
    for r in moves:
        dst = ", ".join(r["leads_to"]) or "—"
        print(f"   - {r['move']} [{r['role']}] -> {dst}")

    cognates = query(
        f"MATCH (m:Movement)-[:IN_ART]->(a:Art {{key:'{args.art}'}}), "
        f"(m)-[:OPENS_FROM]->(p:Position {{key:'{args.start_pos}'}}), "
        f"(m)-[:TRANSLATES_TO]-(c:Movement)-[:IN_ART]->(oa:Art) "
        f"WHERE oa.key <> '{args.art}' "
        f"RETURN DISTINCT m.title AS mine, c.title AS cognate, oa.title AS other_art "
        f"ORDER BY mine, other_art LIMIT 10"
    )
    print(f"\n2. Cross-art cognates to borrow ({len(cognates)}):")
    for r in cognates:
        print(f"   - {r['mine']} <-> {r['cognate']} ({r['other_art']})")

    paths = query(
        f"MATCH (m:Movement)-[:IN_ART]->(a:Art {{key:'{args.art}'}}), "
        f"(m)-[:OPENS_FROM]->(p:Position {{key:'{args.start_pos}'}}) "
        f"MATCH path = SHORTEST 1 (m)-[:BECOMES|SETS_UP|BUILDS_ON*0..8]->(fin:Movement {{key:'{args.target_move}'}}) "
        f"RETURN [n IN nodes(path) | n.title] AS chain, length(path) AS hops "
        f"ORDER BY hops LIMIT 3"
    )
    print(f"\n3. Shortest chains to {args.target_move}:")
    if paths:
        for r in paths:
            print(f"   - {' -> '.join(r['chain'])} ({r['hops']} hops)")
    else:
        print(f"   - No direct morph/setup chain from {art_title} at {pos_title} to {args.target_move}.")

    gaps = query(
        f"MATCH (p:Position) "
        f"WHERE NOT EXISTS {{ MATCH (m:Movement)-[:IN_ART]->(:Art {{key:'{args.art}'}}), (m)-[:OPENS_FROM]->(p) }} "
        f"RETURN p.title AS pos ORDER BY pos LIMIT 8"
    )
    print(f"\n4. Blind spots — positions where {art_title} has 0 legal moves ({len(gaps)} shown):")
    print("   " + ", ".join(r["pos"] for r in gaps))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
