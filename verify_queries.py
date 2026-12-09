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
    if sim.returncode != 0 or "Exchange 1" not in sim.stdout:
        failed += 1
        print(f"FAIL simulate_fight.py: rc={sim.returncode} {sim.stderr.strip()}", file=sys.stderr)

    if failed:
        return 1
    print(f"PASS: {len(stmts)}/{len(stmts)} demo.cypher queries + simulate_fight.py verified against {VAULT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
