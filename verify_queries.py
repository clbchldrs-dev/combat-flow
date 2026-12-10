#!/usr/bin/env python3
"""Verify every query in queries/demo.cypher + simulate_fight.py against the seeded vault."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parent
VAULT = DIR / "vault"
DEMO_CYPHER = DIR / "queries" / "demo.cypher"
RELATE = shutil.which("relate") or str(Path.home() / ".local" / "bin" / "relate")


def main() -> int:
    text = DEMO_CYPHER.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if not line.strip().startswith("//")]
    stmts = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    if not stmts:
        print("error: no queries found in demo.cypher", file=sys.stderr)
        return 1

    failed = 0
    for idx, q in enumerate(stmts, 1):
        proc = subprocess.run(
            [
                RELATE,
                "--snapshot-format",
                "markdown",
                "--markdown-body-properties",
                "text",
                "--database",
                str(VAULT),
                "--mode",
                "table",
                q,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        rows = [r for r in proc.stdout.splitlines() if r.startswith("|")]
        data_rows = max(0, len(rows) - 1)
        if proc.returncode != 0 or data_rows == 0:
            failed += 1
            print(f"FAIL Q{idx:02d}: rc={proc.returncode} rows={data_rows} {proc.stderr.strip()}", file=sys.stderr)

    sim = subprocess.run([sys.executable, str(DIR / "simulate_fight.py")], capture_output=True, text=True, check=False)
    needed = ("Jab BECOMES Collar Tie", "Uppercut BECOMES Underhook", "no answer from Over-Under")
    if sim.returncode != 0 or any(part not in sim.stdout for part in needed):
        failed += 1
        print(f"FAIL simulate_fight.py: rc={sim.returncode} {sim.stderr.strip()}", file=sys.stderr)

    cold = subprocess.run(
        [sys.executable, str(DIR / "tests" / "test_cold_path.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    if cold.returncode != 0 or "PASS:" not in cold.stdout:
        failed += 1
        print(f"FAIL test_cold_path.py: rc={cold.returncode} {cold.stderr.strip()}", file=sys.stderr)

    asks = [
        (["cold"], ("Collar Tie / Jab-to-Grab", "Rear Naked Choke", "Take the Back")),
        (
            ["line", "jab", "rear-naked-choke"],
            ("Jab → Collar Tie / Jab-to-Grab → Snap Down → Take the Back → Rear Naked Choke",),
        ),
        (
            ["line", "jab", "rear naked choke"],
            ("Jab → Collar Tie / Jab-to-Grab → Snap Down → Take the Back → Rear Naked Choke",),
        ),
        (["translate", "osoto-gari"], ("Outside Trip",)),
        (["from", "closed-guard"], ("From Closed Guard:", "Armbar from Guard")),
        (
            ["line", "jab", "seoi-nage"],
            (
                "Jab → Uppercut → Underhook → Seoi Nage",
                "Jab → Collar Tie / Jab-to-Grab → Underhook → Seoi Nage",
            ),
        ),
    ]
    for args, needles in asks:
        proc = subprocess.run(
            [sys.executable, str(DIR / "ask.py"), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or any(part not in proc.stdout for part in needles):
            failed += 1
            print(
                f"FAIL ask.py {' '.join(args)}: rc={proc.returncode} {proc.stderr.strip()} {proc.stdout.strip()}",
                file=sys.stderr,
            )
    missing = subprocess.run(
        [sys.executable, str(DIR / "ask.py"), "translate", "not-a-move"],
        capture_output=True,
        text=True,
        check=False,
    )
    if missing.returncode == 0:
        failed += 1
        print("FAIL ask.py translate not-a-move: expected a non-zero exit", file=sys.stderr)

    if failed:
        return 1
    print(
        f"PASS: {len(stmts)}/{len(stmts)} demo.cypher queries + simulate_fight.py + cold-path demo + ask.py verified against {VAULT}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
