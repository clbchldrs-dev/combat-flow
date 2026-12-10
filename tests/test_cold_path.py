#!/usr/bin/env python3
"""Verify the cold-path judge demo against a temporary copy of vault/.

1. Copy vault/ to a temp directory (committed vault stays untouched).
2. Run the cold-path query -> assert 3 cold titles in order.
3. Copy demo/burn-collar-tie.md into temp vault/RepBurn/burn-collar-tie.md.
4. Rerun the cold-path query -> assert 2 cold titles in order.
5. Delete the temp directory.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "vault"
DEMO_BURN = ROOT / "demo" / "burn-collar-tie.md"
RELATE = (
    os.environ.get("RELATE_BIN")
    or shutil.which("relate")
    or str(Path.home() / ".local" / "bin" / "relate")
)

COLD_QUERY = (
    "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})"
    "-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) "
    "UNWIND nodes(p) AS step "
    "WITH step "
    "WHERE step:Movement "
    "AND NOT EXISTS { MATCH (:Profile {key:'caleb-signature'})-[:PRACTICES]->(step) } "
    "AND NOT EXISTS { MATCH (:RepBurn)-[:OF_MOVEMENT]->(step) } "
    "RETURN step.title AS cold "
    "ORDER BY cold"
)

EXPECTED_BEFORE = [
    "Collar Tie / Jab-to-Grab",
    "Rear Naked Choke",
    "Take the Back",
]

EXPECTED_AFTER = [
    "Rear Naked Choke",
    "Take the Back",
]


def run_cold_query(db_path: Path) -> list[str]:
    proc = subprocess.run(
        [
            RELATE,
            "--snapshot-format",
            "markdown",
            "--markdown-body-properties",
            "text",
            "--database",
            str(db_path),
            "--mode",
            "jsonl",
            "--max-rows",
            "0",
            COLD_QUERY,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    titles: list[str] = []
    for line in proc.stdout.splitlines():
        if not line.startswith("{"):
            continue
        obj = json.loads(line)
        if "cold" in obj:
            titles.append(obj["cold"])
    return titles


def main() -> int:
    if not DEMO_BURN.is_file():
        print(f"FAIL: missing {DEMO_BURN}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="combat-flow-cold-") as tmp:
        tmp_vault = Path(tmp) / "vault"
        shutil.copytree(
            VAULT,
            tmp_vault,
            ignore=shutil.ignore_patterns(".relate", ".relate.lock", ".relate.writer"),
        )

        before = run_cold_query(tmp_vault)
        if before != EXPECTED_BEFORE:
            print(
                f"FAIL before copy: expected {EXPECTED_BEFORE}, got {before}",
                file=sys.stderr,
            )
            return 1

        shutil.copy2(DEMO_BURN, tmp_vault / "RepBurn" / "burn-collar-tie.md")

        after = run_cold_query(tmp_vault)
        if after != EXPECTED_AFTER:
            print(
                f"FAIL after copy: expected {EXPECTED_AFTER}, got {after}",
                file=sys.stderr,
            )
            return 1

    print(
        f"PASS: cold-path demo verified ({len(EXPECTED_BEFORE)} -> {len(EXPECTED_AFTER)} cold moves)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
