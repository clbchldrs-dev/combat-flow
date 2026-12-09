#!/usr/bin/env python3
"""Resolve a fight from vault edges. No invented odds.

Each fighter may play a movement their art (or profile) owns that OPENS_FROM
the current position. They nominate the one with the best LEADS_TO for them.
If the nominated pair has EXPOSES_TO or BECOMES, that edge decides and the
attacker's destination is cancelled. Otherwise the better destination wins.
A side with no legal movement has lost.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "vault"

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
            "relate",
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
    if pos["control"] == "advantage-top" and pos["rank"] is not None:
        return float(pos["rank"])
    return CONTROL_SCORE[pos["control"]]


def best_dest(positions: dict, move: dict) -> tuple[float, str] | None:
    if not move["leads"]:
        return None
    return min((dest_score(positions, k), k) for k in move["leads"])


def move_score(positions: dict, move: dict) -> float:
    found = best_dest(positions, move)
    if found is None:
        return 40.0
    return found[0]


def connects(edges, src: str, opp_legal: set[str]) -> bool:
    for rel in ("BECOMES", "EXPOSES_TO"):
        if edges[rel].get(src, set()) & opp_legal:
            return True
        for other in opp_legal:
            if src in edges[rel].get(other, set()):
                return True
    return False


def nominate(positions, edges, legal: list[dict], opp_legal: set[str]) -> dict:
    def key(move: dict):
        linked = 0 if connects(edges, move["key"], opp_legal) else 1
        return (move_score(positions, move), linked, move["key"])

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
        "Each side plays a move it owns that OPENS_FROM the position, "
        "choosing the best LEADS_TO. EXPOSES_TO or BECOMES on that pair cancels the attack."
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
                play = min(still, key=lambda m: (move_score(positions, m), m["key"]))
                print(f"  {full}: {play['title']} ({play['role']})")
                if play["role"] == "submission":
                    print(f"  decide: {play['title']} finishes. {empty} has no answer.")
                    print(f"  → {full}")
                    return
            print(f"  decide: {empty} has no answer from {here['title']}.")
            print(f"  → {full}")
            return
        a_move = nominate(positions, edges, legal_a, {m["key"] for m in legal_b})
        b_move = nominate(positions, edges, legal_b, {m["key"] for m in legal_a})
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
            sa, sb = move_score(positions, a_move), move_score(positions, b_move)
            if sa < sb:
                owner, move = title_a, a_move
                reason = (
                    f"LEADS_TO {positions[best_dest(positions, a_move)[1]]['title']} "
                    f"beats LEADS_TO {positions[best_dest(positions, b_move)[1]]['title']}"
                )
            elif sb < sa:
                owner, move = title_b, b_move
                reason = (
                    f"LEADS_TO {positions[best_dest(positions, b_move)[1]]['title']} "
                    f"beats LEADS_TO {positions[best_dest(positions, a_move)[1]]['title']}"
                )
            else:
                print(f"  decide: both stay. {a_move['title']} and {b_move['title']} share a destination score.")
                print("  → draw")
                return
        dest_key = best_dest(positions, move)[1]
        dest = positions[dest_key]
        print(f"  decide: {reason}")
        print(f"  → {dest['title']} ({owner})")
        print()
        if move["role"] == "submission" and dest_key == pos:
            print(f"Finish: {owner} hits {move['title']} at {dest['title']}.")
            return
        pos = dest_key
    print("Stop: eight exchanges.")


def resolve_outcome(
    side_a: str,
    side_b: str,
    positions: dict,
    movements: dict,
    edges: dict,
    profiles: dict,
    arts: dict,
) -> str:
    """Return 'a', 'b', or 'draw' for side_a vs side_b using only vault edges."""
    _, own_a = roster(side_a, movements, profiles, arts)
    _, own_b = roster(side_b, movements, profiles, arts)
    pos = "standing"
    seen: set[tuple] = set()
    for _ in range(1, 9):
        legal_a = [movements[k] for k in sorted(own_a) if pos in movements[k]["opens"]]
        legal_b = [movements[k] for k in sorted(own_b) if pos in movements[k]["opens"]]
        if not legal_a and not legal_b:
            return "draw"
        if not legal_a:
            return "b"
        if not legal_b:
            return "a"
        a_move = nominate(positions, edges, legal_a, {m["key"] for m in legal_b})
        b_move = nominate(positions, edges, legal_b, {m["key"] for m in legal_a})
        stamp = (pos, a_move["key"], b_move["key"])
        if stamp in seen:
            return "draw"
        seen.add(stamp)
        winner, taken, _ = resolve(edges, a_move, b_move)
        if winner == "a":
            owner, move = "a", taken
        elif winner == "b":
            owner, move = "b", taken
        else:
            sa, sb = move_score(positions, a_move), move_score(positions, b_move)
            if sa < sb:
                owner, move = "a", a_move
            elif sb < sa:
                owner, move = "b", b_move
            else:
                return "draw"
        dest_key = best_dest(positions, move)[1]
        if move["role"] == "submission" and dest_key == pos:
            return owner
        pos = dest_key
    return "draw"


def matrix() -> None:
    positions, movements, edges, profiles, arts = load()
    art_keys = sorted(k for k in arts if any(k in m["arts"] for m in movements.values()))
    tally = {k: [0, 0, 0] for k in art_keys}  # W, D, L
    for i, a in enumerate(art_keys):
        for b in art_keys[i + 1 :]:
            res = resolve_outcome(a, b, positions, movements, edges, profiles, arts)
            if res == "a":
                tally[a][0] += 1
                tally[b][2] += 1
            elif res == "b":
                tally[b][0] += 1
                tally[a][2] += 1
            else:
                tally[a][1] += 1
                tally[b][1] += 1
    ranked = sorted(art_keys, key=lambda k: (-tally[k][0], -tally[k][1], arts[k]))
    print(f"Round-robin across {len(art_keys)} seeded arts (pure vault edges, zero invented odds):")
    print(f"{'Art':<24} {'W':>3} {'D':>3} {'L':>3}")
    print("-" * 36)
    for k in ranked:
        w, d, l = tally[k]
        print(f"{arts[k]:<24} {w:>3} {d:>3} {l:>3}")


def main() -> None:
    args = sys.argv[1:]
    if len(args) == 1 and args[0] == "--matrix":
        matrix()
    elif len(args) == 3 and args[0] == "--profile":
        fight(args[1], args[2])
    elif len(args) == 2:
        fight(args[0], args[1])
    else:
        fight("boxing", "judo")


if __name__ == "__main__":
    main()
