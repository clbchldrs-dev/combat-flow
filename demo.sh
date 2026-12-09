#!/usr/bin/env bash
# Combat Flow — 2-minute judge walkthrough (Relate v1.5.0 native markdown vault + fight simulator)
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
VAULT="$DIR/vault"
RELATE="${RELATE_BIN:-$(command -v relate || echo "$HOME/.local/bin/relate")}"

run_q() {
  local title="$1" query="$2"
  echo ""
  echo "=== $title ==="
  "$RELATE" --snapshot-format markdown --markdown-body-properties text \
    --database "$VAULT" --mode table "$query"
}

echo "Combat Flow — Relate Judge Walkthrough"
"$RELATE" --version

run_q "1. Seeded Vault Counts (145 nodes across 10 labels)" \
  "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label"

run_q "2. The Pitch: Jab -> ... -> Rear Naked Choke" \
  "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) RETURN [n IN nodes(p) | n.title] AS line"

run_q "3. Cross-Art Combos (standing position-matched proposals)" \
  "MATCH (mine:Movement)-[:TRANSLATES_TO]->(look:Movement)-[:SETS_UP|BECOMES]->(next:Movement) WHERE next.key <> mine.key AND NOT (mine)-[:SETS_UP|INVITES|BECOMES]->(next) AND mine.mechanic <> next.mechanic MATCH (mine)-[:OPENS_FROM]->(src:Position {key:'standing'})<-[:OPENS_FROM]-(look), (next)-[:OPENS_FROM]->(src) WITH mine.title AS yours, look.title AS looks_like, collect(DISTINCT next.title)[0..2] AS then_do RETURN yours, looks_like, then_do ORDER BY yours LIMIT 8"

run_q "4. Unarmed <-> Armed Cognates" \
  "MATCH (u:Art {armed:false})<-[:IN_ART]-(m1)-[:TRANSLATES_TO]-(m2)-[:IN_ART]->(w:Art {armed:true}) RETURN DISTINCT u.title AS unarmed, m1.title AS movement, m2.title AS armed_cognate, w.title AS armed_art ORDER BY unarmed LIMIT 8"

echo ""
echo "=== 5. Deterministic Fight Simulator (Boxing vs Judo) ==="
python3 "$DIR/simulate_fight.py"
