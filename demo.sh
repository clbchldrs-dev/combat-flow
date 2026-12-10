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

echo ""
echo "=== Ask without Cypher ==="
python3 "$DIR/ask.py" cold
echo ""
python3 "$DIR/ask.py" line jab rear-naked-choke
echo ""
python3 "$DIR/ask.py" line jab seoi-nage
echo ""
python3 "$DIR/ask.py" translate osoto-gari
echo ""
python3 "$DIR/ask.py" from closed-guard

run_q "1. Seeded Vault Counts (161 nodes across 10 labels)" \
  "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label"

run_q "2. The Pitch: Jab -> ... -> Rear Naked Choke" \
  "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) RETURN [n IN nodes(p) | n.title] AS line"

run_q "3. Cold-Path Demo: 3 of 5 movements unburned" \
  "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) UNWIND nodes(p) AS step WITH step WHERE step:Movement AND NOT EXISTS { MATCH (:Profile {key:'caleb-signature'})-[:PRACTICES]->(step) } AND NOT EXISTS { MATCH (:RepBurn)-[:OF_MOVEMENT]->(step) } RETURN step.title AS cold ORDER BY cold"

run_q "4. Cross-Art Combos (standing position-matched proposals)" \
  "MATCH (mine:Movement)-[:TRANSLATES_TO]->(look:Movement)-[:SETS_UP|BECOMES]->(next:Movement) WHERE next.key <> mine.key AND NOT (mine)-[:SETS_UP|INVITES|BECOMES]->(next) AND mine.mechanic <> next.mechanic MATCH (mine)-[:OPENS_FROM]->(src:Position {key:'standing'})<-[:OPENS_FROM]-(look), (next)-[:OPENS_FROM]->(src) WITH mine.title AS yours, look.title AS looks_like, collect(DISTINCT next.title)[0..2] AS then_do RETURN yours, looks_like, then_do ORDER BY yours LIMIT 8"

run_q "5. Unarmed <-> Armed Cognates" \
  "MATCH (u:Art {armed:false})<-[:IN_ART]-(m1)-[:TRANSLATES_TO]-(m2)-[:IN_ART]->(w:Art {armed:true}) RETURN DISTINCT u.title AS unarmed, m1.title AS movement, m2.title AS armed_cognate, w.title AS armed_art ORDER BY unarmed LIMIT 8"

run_q "6. 3D MoCap-Grounded Movements & Cross-Art Cognates (Szczesna 2021 + MADS 2017)" \
  "MATCH (s:Sighting {kind:'mocap'})-[:OF_MOVE]->(m:Movement) MATCH (s)-[:IN_GAME]->(g:Game) OPTIONAL MATCH (m)-[:TRANSLATES_TO]-(c:Movement) RETURN g.title AS dataset, m.title AS movement, collect(DISTINCT c.title) AS cognates ORDER BY dataset, movement"

echo ""
echo "=== 7. Deterministic Fight Simulator (Boxing vs Judo) ==="
python3 "$DIR/simulate_fight.py"
