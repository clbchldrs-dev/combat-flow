#!/usr/bin/env python3
"""Resolve a fight from vault edges. No invented odds.

Each fighter may play a movement their art (or profile) owns that OPENS_FROM
the current position. A move that answers the opponent (their move BECOMES
yours, or EXPOSES_TO yours) outranks a raw pin upgrade, and a move that only
EXPOSES_TO the opponent is a last resort. Arrival is the smallest LEADS_TO
improvement, not the best pin on the card. A submission finishes in place.
A side with no legal movement has lost.
"""

from __future__ import annotations

import json
import os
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

# Lower is better for the fighter who completes the movement.
CONTROL_SCORE = {
    "advantage-top": 4.5,
    "contested": 8,
    "neutral": 12,
    "advantage-bottom": 16,
    "defensive": 20,
}


def query(statement: str) -> list[dict]:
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
            statement,
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    rows = []
    for line in proc.stdout.splitlines():
        if not line.startswith("{"):
            continue
        obj = json.loads(line)
        if "error" in obj or "rowCap" in obj:
            continue
        rows.append(obj)
    return rows


def load():
    positions = {
        r["key"]: r
        for r in query(
            "MATCH (p:Position) "
            "RETURN p.key AS key, p.title AS title, p.control AS control, p.rank AS rank"
        )
    }
    movements = {}
    for r in query(
        "MATCH (m:Movement) "
        "OPTIONAL MATCH (m)-[:IN_ART]->(a:Art) "
        "OPTIONAL MATCH (m)-[:OPENS_FROM]->(o:Position) "
        "OPTIONAL MATCH (m)-[:LEADS_TO]->(l:Position) "
        "RETURN m.key AS key, m.title AS title, m.role AS role, "
        "collect(DISTINCT a.key) AS arts, collect(DISTINCT o.key) AS opens, "
        "collect(DISTINCT l.key) AS leads"
    ):
        movements[r["key"]] = {
            "key": r["key"],
            "title": r["title"],
            "role": r["role"],
            "arts": [k for k in r["arts"] if k],
            "opens": [k for k in r["opens"] if k],
            "leads": [k for k in r["leads"] if k],
        }
    edges: dict[str, dict[str, set[str]]] = {
        "BECOMES": {},
        "EXPOSES_TO": {},
        "INVITES": {},
        "SETS_UP": {},
    }
    for r in query(
        "MATCH (a:Movement)-[e:BECOMES|EXPOSES_TO|INVITES|SETS_UP]->(b:Movement) "
        "RETURN a.key AS src, type(e) AS rel, b.key AS dst"
    ):
        edges[r["rel"]].setdefault(r["src"], set()).add(r["dst"])
    profiles = {
        r["profile"]: {"title": r["title"], "moves": [k for k in r["moves"] if k]}
        for r in query(
            "MATCH (p:Profile)-[:PRACTICES]->(m:Movement) "
            "RETURN p.key AS profile, p.title AS title, collect(m.key) AS moves"
        )
    }
    arts = {
        r["key"]: r["title"]
        for r in query("MATCH (a:Art) RETURN a.key AS key, a.title AS title")
    }
    return positions, movements, edges, profiles, arts


def dest_score(positions: dict, key: str) -> float:
    pos = positions[key]
    if pos.get("control") == "advantage-top" and pos.get("rank") is not None:
        return float(pos["rank"])
    return CONTROL_SCORE.get(pos.get("control"), 12.0)


def arrival(positions: dict, move: dict, here: str) -> tuple[float, str] | None:
    """Where this move actually lands from `here`.

    A submission that lists the current position finishes there. Otherwise
    take the smallest strict improvement. A listed mount does not erase a
    listed side control.
    """
    leads = move["leads"]
    if not leads:
        return None
    if move["role"] == "submission" and here in leads:
        return (dest_score(positions, here), here)
    here_score = dest_score(positions, here)
    better = [(dest_score(positions, k), k) for k in leads if dest_score(positions, k) < here_score]
    if better:
        return max(better)
    if here in leads:
        return (here_score, here)
    return min((dest_score(positions, k), k) for k in leads)


def move_score(positions: dict, move: dict, here: str) -> float:
    found = arrival(positions, move, here)
    if found is None:
        return 40.0
    return found[0]


def link_rank(edges, src: str, opp_legal: set[str]) -> int:
    """0 answer, 1 morph, 2 plain, 3 self-exposed.

    ponytail: BECOMES and EXPOSES_TO only. INVITES/SETS_UP stay chain
    metadata until a fight needs them as nomination.
    """
    punish = morph = exposed = False
    for other in opp_legal:
        if src in edges["BECOMES"].get(other, ()) or src in edges["EXPOSES_TO"].get(other, ()):
            punish = True
        if other in edges["BECOMES"].get(src, ()):
            morph = True
        if other in edges["EXPOSES_TO"].get(src, ()):
            exposed = True
    if exposed and not punish:
        return 3
    if punish:
        return 0
    if morph:
        return 1
    return 2


def nominate(positions, edges, legal: list[dict], opp_legal: set[str], here: str) -> dict:
    def key(move: dict):
        return (
            link_rank(edges, move["key"], opp_legal),
            move_score(positions, move, here),
            move["key"],
        )

    return min(legal, key=key)


def resolve(edges, a_move: dict, b_move: dict) -> tuple[str, dict, str]:
    """Return (winner 'a'|'b', resolved move, reason)."""
    a_key, b_key = a_move["key"], b_move["key"]
    if b_key in edges["EXPOSES_TO"].get(a_key, set()):
        return "b", b_move, f"{a_move['title']} EXPOSES_TO {b_move['title']}"
    if a_key in edges["EXPOSES_TO"].get(b_key, set()):
        return "a", a_move, f"{b_move['title']} EXPOSES_TO {a_move['title']}"
    if b_key in edges["BECOMES"].get(a_key, set()):
        return "b", b_move, f"{a_move['title']} BECOMES {b_move['title']}"
    if a_key in edges["BECOMES"].get(b_key, set()):
        return "a", a_move, f"{b_move['title']} BECOMES {a_move['title']}"
    return "", {}, ""


def roster(name: str, movements, profiles, arts) -> tuple[str, set[str]]:
    if name in profiles:
        return profiles[name]["title"], set(profiles[name]["moves"])
    if name in arts:
        owned = {k for k, m in movements.items() if name in m["arts"]}
        return arts[name], owned
    known = ", ".join(sorted(arts) + sorted(profiles))
    raise SystemExit(f"unknown side {name!r}. known: {known}")


def fight(side_a: str, side_b: str) -> None:
    positions, movements, edges, profiles, arts = load()
    title_a, own_a = roster(side_a, movements, profiles, arts)
    title_b, own_b = roster(side_b, movements, profiles, arts)
    pos = "standing"
    seen: set[tuple] = set()
    print(f"{title_a} vs {title_b}")
    print(
        "Each side plays a move it owns that OPENS_FROM the position. "
        "An answer (BECOMES, EXPOSES_TO) outranks a better pin. "
        "Arrival is the smallest LEADS_TO improvement. A submission finishes in place."
    )
    print()
    for n in range(1, 9):
        here = positions[pos]
        legal_a = [
            movements[k] for k in sorted(own_a) if pos in movements[k]["opens"]
        ]
        legal_b = [
            movements[k] for k in sorted(own_b) if pos in movements[k]["opens"]
        ]
        print(f"Exchange {n} — {here['title']}")
        if not legal_a or not legal_b:
            empty, full = (title_a, title_b) if not legal_a else (title_b, title_a)
            still = legal_b if not legal_a else legal_a
            print(f"  {empty}: no movement OPENS_FROM {here['title']}")
            if still:
                play = min(still, key=lambda m: (move_score(positions, m, pos), m["key"]))
                if play["role"] == "submission":
                    print(f"  {full}: {play['title']} ({play['role']})")
                    print(f"  decide: {play['title']} finishes. {empty} has no answer.")
                    print(f"  → {full}")
                    return
            print(f"  decide: {empty} has no answer from {here['title']}.")
            print(f"  → {full}")
            return
        a_legal = {m["key"] for m in legal_a}
        b_legal = {m["key"] for m in legal_b}
        a_move = nominate(positions, edges, legal_a, b_legal, pos)
        b_move = nominate(positions, edges, legal_b, a_legal, pos)
        stamp = (pos, a_move["key"], b_move["key"])
        print(f"  {title_a}: {a_move['title']}")
        print(f"  {title_b}: {b_move['title']}")
        if stamp in seen:
            print("  decide: same position, same pair. The exchange does not change.")
            print("  → draw")
            return
        seen.add(stamp)
        winner, taken, reason = resolve(edges, a_move, b_move)
        if winner == "a":
            owner, move = title_a, taken
        elif winner == "b":
            owner, move = title_b, taken
        else:
            sa, sb = move_score(positions, a_move, pos), move_score(positions, b_move, pos)
            land_a = arrival(positions, a_move, pos)[1]
            land_b = arrival(positions, b_move, pos)[1]
            if sa < sb:
                owner, move = title_a, a_move
                reason = (
                    f"LEADS_TO {positions[land_a]['title']} "
                    f"beats LEADS_TO {positions[land_b]['title']}"
                )
            elif sb < sa:
                owner, move = title_b, b_move
                reason = (
                    f"LEADS_TO {positions[land_b]['title']} "
                    f"beats LEADS_TO {positions[land_a]['title']}"
                )
            else:
                print(f"  decide: both stay. {a_move['title']} and {b_move['title']} share a destination score.")
                print("  → draw")
                return
        found = arrival(positions, move, pos)
        dest_key = found[1] if found else pos
        dest = positions[dest_key]
        print(f"  decide: {reason}")
        print(f"  → {dest['title']} ({owner})")
        print()
        if move["role"] == "submission" and dest_key == pos:
            print(f"Finish: {owner} hits {move['title']} at {dest['title']}.")
            return
        pos = dest_key
    print("Stop: eight exchanges.")


def main() -> None:
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "--profile":
        fight(args[1], args[2])
    elif len(args) == 2:
        fight(args[0], args[1])
    else:
        fight("boxing", "judo")


if __name__ == "__main__":
    main()
