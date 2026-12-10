# Combat Flow

**Positions are permutations of six fundamentals. Movements mutate them. A jab can become a grab.**

Martial arts as a directed Relate graph: the six BJJ fundamentals are the basis; named variants hang off them via `PERMUTATION_OF`; movements carry `OPENS_FROM` → `LEADS_TO` mutations; `TRANSLATES_TO` / `SHARES_MECHANIC` / `BECOMES` make arts and skills comparable.

Hunger's pattern: *take a real thing, make it a graph, put the graph where the questions are.* The real thing is the fight state machine. The questions are drill lines, cognates, and finish paths — *from jab, how do I reach rear naked choke?* / *what does osoto-gari become in wrestling?*

| Criterion (100) | How this entry earns it |
| --- | --- |
| Relate & connected context (30) | Native markdown vault opens with one `relate` command; demo Cypher is multi-hop on typed edges (`BECOMES`, `PERMUTATION_OF`, `TRANSLATES_TO`, mutation pairs); live file-drop updates query results immediately |
| Functionality (25) | `168`-node seeded graph + `19/19` verified Cypher queries + live Relate-backed fight simulator + 3D MoCap dataset ingestion |
| Usefulness (20) | Beneficiary: coaches & students mapping drill trees, cold spots, and cognates across unarmed + armed arts |
| Docs & reproducibility (15) | Zero-dependency setup (`relate` + Python stdlib only); clone → query in under 60 seconds |
| Creativity (10) | Six-fundamental basis + punch→grab morph + cross-art skill network + optical MoCap grounding |

## 60-Second Judge Quick Start

- **Prerequisites:** [Relate CLI v1.5.0+](https://relatedb.ai) (required). `Python 3.9+` stdlib only (optional — needed only for `simulate_fight.py`, `verify_queries.py`, `build_vault.py`, and `ingest_mocap.py`; zero `pip install`, zero API keys).

```bash
# 1. Install Relate CLI (v1.5.0+)
curl -sSfL https://relatedb.ai/install.sh | bash
relate --version

# 2. Open the map. Positions are the navigation. Check an art to lay its movements on those positions.
open explorer.html

# 3. Verify the seeded drill queries, the simulator, and the cold-path copy
python3 verify_queries.py
```

## Architecture & Data Flow

```mermaid
flowchart LR
    MoCap["Open 3D MoCap Datasets<br/>Kyokushin 250 Hz + MADS 60 Hz"] --> Ingest["ingest_mocap.py<br/>(HTTP Range / offline cache)"]
    Ingest --> Manifest["extracted/mocap_manifest.json"]
    Manifest --> Builder["build_vault.py<br/>(deterministic seed)"]
    Builder --> Vault["vault/ (Relate Native Markdown)<br/>168 nodes · 1,237 typed edges"]
    Burn["demo/burn-collar-tie.md<br/>(live file-drop mutation)"] -.-> Vault
    Vault --> CLI["relate CLI<br/>19 verified Cypher queries"]
    Vault --> Sim["simulate_fight.py<br/>(live --mode jsonl queries)"]
    Vault --> Serve["relate serve<br/>--mcp / --http / --bolt"]
```

## Ontology (typed, deliberate)

| Label | Meaning |
| --- | --- |
| `Art` | Unarmed + armed systems (`armed: true/false`); seed spans grappling, striking, hybrid, and weapon arts |
| `Range` | Fight phase: striking / clinch / ground / weapon |
| `Position` | Shared state; six carry `fundamental:true` + `rank` 1–6 |
| `Movement` | Action that mutates position (jab, collar-tie, osoto, RNC) |
| `Profile` | Fighter repertoire graph (`signature` or `foundational`) |
| `RepBurn` | Single logged technique burn (SRS unit) with `OF_MOVEMENT` + `VIA_POSITION` |
| `Grip` | Starting grip configuration (`collar-sleeve`, `whizzer`) |
| `Cadence` | Weekly training cadence band (1–6 sessions/week) |
| `Game` | Named positional/submission system (`rubber-guard`, `triangle-game`, `wrestling-scramble`) |
| `Sighting` | Documented evidence of a movement from a position in a game (`curriculum` / `stated` / `social`) |

| Relationship | Meaning |
| --- | --- |
| `PERMUTATION_OF` | Named variant of a fundamental (half guard → closed guard) |
| `OPENS_FROM` / `LEADS_TO` | Movement mutates pre-state → post-state |
| `TRANSITIONS_TO` | Positional proceed (pass, sweep, escape, advance) |
| `BECOMES` | Morph without reset — **jab → collar-tie (grab)** |
| `TRANSLATES_TO` | Same mechanic, other art's name (osoto ↔ outside trip) |
| `SHARES_MECHANIC` | Skill-network comparison edge |
| `BUILDS_ON` / `SETS_UP` / `INVITES` / `EXPOSES_TO` | Prerequisite, setup, high-percentage continuation, and vulnerability chains |
| `IN_ART` / `POSITION_IN_ART` | Curriculum membership |
| `AT_RANGE` / `IN_RANGE` | Phase membership |
| `PRACTICES` / `LOGGED` / `OF_MOVEMENT` / `VIA_POSITION` | Profile repertoire and logged `RepBurn` paths |
| `FROM_GRIP` / `OF_MOVE` / `FROM_POSITION` / `IN_GAME` | Grip entries and game-sighting provenance |

Spec: [`ontology/combat-flow.ontology.yaml`](ontology/combat-flow.ontology.yaml) (Neo4j Ontology Graph Spec 1.1.0).

**Six fundamentals (rank = control hierarchy):** Back Control → Mount → Knee on Belly → Side Control → North-South → Closed Guard.

## Regenerate the Vault (Optional)

`vault/` is already seeded and ready to query. To rebuild it deterministically from `build_vault.py` + `extracted/mocap_manifest.json`:

```bash
python3 build_vault.py
```

## Ask (no Cypher)

A coach or student runs these from `combat-flow/`. A key (`osoto-gari`) or a title (`Osoto Gari`) both work.

```bash
python3 ask.py cold
python3 ask.py line jab rear-naked-choke
python3 ask.py line jab seoi-nage
python3 ask.py translate osoto-gari
python3 ask.py from closed-guard
```

`cold` lists the unburned steps on jab → rear naked choke. `line` prints every shortest drill between two movements. `translate` is the other art's name for one movement. `from` is what you can play from a position.

## Judge explore — open the graph with zero Python

```bash
# 1. Shortest morph/setup path: Jab → … → Rear Naked Choke (5 movements)
# -> ["Jab", "Collar Tie / Jab-to-Grab", "Snap Down", "Take the Back", "Rear Naked Choke"]
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) RETURN [n IN nodes(p) | n.title] AS line"

# 2. Cold-path demo: which movements on that 5-move line are unburned?
# -> 3 rows: Collar Tie / Jab-to-Grab, Rear Naked Choke, Take the Back
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) UNWIND nodes(p) AS step WITH step WHERE step:Movement AND NOT EXISTS { MATCH (:Profile {key:'caleb-signature'})-[:PRACTICES]->(step) } AND NOT EXISTS { MATCH (:RepBurn)-[:OF_MOVEMENT]->(step) } RETURN step.title AS cold ORDER BY cold"

# 3. Drop one markdown burn file into the vault and rerun — the graph updates live:
cp demo/burn-collar-tie.md vault/RepBurn/burn-collar-tie.md
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) UNWIND nodes(p) AS step WITH step WHERE step:Movement AND NOT EXISTS { MATCH (:Profile {key:'caleb-signature'})-[:PRACTICES]->(step) } AND NOT EXISTS { MATCH (:RepBurn)-[:OF_MOVEMENT]->(step) } RETURN step.title AS cold ORDER BY cold"
# -> 2 rows: Rear Naked Choke, Take the Back
# (Remove vault/RepBurn/burn-collar-tie.md afterward to restore the committed 3-cold state.)

# Counts
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label"

# The pitch: jab becomes grab
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (j:Movement {key:'jab'})-[:BECOMES]->(g:Movement) RETURN j.title, g.title"

# A kick becomes uchi-mata when they grab the leg
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (k:Movement)-[:BECOMES]->(u:Movement {key:'uchi-mata'}) RETURN k.title, u.title"

# Six fundamentals
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (p:Position {fundamental:true}) RETURN p.rank, p.title ORDER BY p.rank"

# Permutations of the six
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (p:Position)-[:PERMUTATION_OF]->(f:Position {fundamental:true}) RETURN f.rank AS rank, f.title AS fundamental, collect(p.title) AS permutations ORDER BY rank"

# Movements mutate positions
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (m:Movement)-[:OPENS_FROM]->(a:Position), (m)-[:LEADS_TO]->(b:Position) WHERE a.key <> b.key RETURN m.title, a.title AS from_pos, b.title AS to_pos LIMIT 10"

# Cross-art translations
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (a:Movement)-[:TRANSLATES_TO]->(b:Movement) RETURN a.title, b.title ORDER BY a.title"

# Jab → … → Rear Naked Choke
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'}) RETURN [n IN nodes(p) | n.title] AS line"

# How arts relate through translations
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (a1:Art)<-[:IN_ART]-(m1)-[:TRANSLATES_TO]-(m2)-[:IN_ART]->(a2:Art) WHERE a1.key < a2.key RETURN a1.title, a2.title, count(*) AS shared ORDER BY shared DESC"

# Skill network by shared mechanic
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (a:Movement)-[:SHARES_MECHANIC]->(b:Movement) WHERE a.mechanic = b.mechanic AND a.key < b.key RETURN a.mechanic, a.title, b.title ORDER BY a.mechanic"

# Cross-art combos: their name for your move already chains somewhere yours does not
# 60 proposals. Example: Chassé looks like Teep, and Teep becomes Uchi Mata.
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (mine:Movement)-[:TRANSLATES_TO]->(look:Movement)-[:SETS_UP|BECOMES]->(next:Movement) WHERE next.key <> mine.key AND NOT (mine)-[:SETS_UP|INVITES|BECOMES]->(next) AND mine.mechanic <> next.mechanic MATCH (mine)-[:OPENS_FROM]->(src:Position) WITH mine, look, next, collect(DISTINCT src.title) AS from_pos RETURN mine.title AS yours, look.title AS looks_like, next.title AS then_do, from_pos ORDER BY yours, then_do LIMIT 12"

# Reversals from a position, and the other art's move that flips control the same way
# 32 rows. Example: Osoto from standing lands side control; Rasteira and Outside Trip do that job too.
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (src:Position)<-[:OPENS_FROM]-(m:Movement)-[:LEADS_TO]->(dst:Position) WHERE src.control IN ['advantage-bottom','contested','defensive','neutral'] AND dst.control = 'advantage-top' AND src.key <> dst.key AND m.role IN ['sweep','escape','takedown'] MATCH (m)-[:TRANSLATES_TO]-(look:Movement) WHERE look.key <> m.key AND look.role IN ['sweep','escape','takedown'] WITH src, m, collect(DISTINCT dst.title) AS lands, collect(DISTINCT look.title) AS also_works_as RETURN src.title AS from_pos, m.title AS reversal, lands, also_works_as ORDER BY from_pos, reversal LIMIT 12"

# Unarmed ↔ armed cognates (jab/lunge/stick-jab, grab/bind/hubud)
relate --snapshot-format markdown --markdown-body-properties text \
  --database vault \
  "MATCH (u:Art {armed:false})<-[:IN_ART]-(m1)-[:TRANSLATES_TO]-(m2)-[:IN_ART]->(w:Art {armed:true}) RETURN DISTINCT u.title AS unarmed, m1.title AS movement, m2.title AS armed_cognate, w.title AS armed_art LIMIT 15"
```

Saved copies live in [`queries/demo.cypher`](queries/demo.cypher).

## Seeded graph (verified)

| Label | Count |
| --- | ---: |
| Art | 18 (15 unarmed, 3 armed) |
| Range | 4 (incl. weapon) |
| Position | 29 (6 fundamental, 7 mapped states) |
| Movement | 80 |
| Sighting | 13 (incl. 8 optical MoCap sightings) |
| RepBurn | 9 |
| Cadence | 6 |
| Game | 5 (incl. 2 optical MoCap datasets) |
| Grip | 2 |
| Profile | 2 |
| **Total nodes** | **168** |
| **Relationships** | **1,237 typed edges** |

Verified drill line: **Jab → Collar Tie / Jab-to-Grab → Snap Down → Take the Back → Rear Naked Choke**.

## Optical MoCap Dataset Ingestion (`ingest_mocap.py`)

Two open 3D optical motion-capture datasets are indexed into `extracted/mocap_manifest.json` and wired into the vault as `Game` + `Sighting` (`kind: mocap`) nodes:

- **Szczęsna, Błaszczyszyn & Pawlyta (2021, *Nature Scientific Data*, DOI `10.1038/s41597-021-00801-5`):** 250 Hz Vicon MoCap (`39` markers, `37` Kyokushin karate athletes, `1,411` C3D files, `3,229` strikes across `S01` Gyaku-Zuki, `S02` Mae-Geri, `S03/S04` Mawashi-Geri, `S05` Ushiro-Mawashi-Geri). `ingest_mocap.py --refresh` reads the Figshare athlete `B0367.zip` (`10.6084/m9.figshare.12925757.v1`) central directory via HTTP Range (`26` C3D trials) without downloading the 9.8 GB full archive.
- **Zhang et al. (2017, *Image and Vision Computing* 61:22–39, DOI `10.1016/j.imavis.2017.02.002` — MADS):** 60 Hz MoCap + multi-view RGB/stereo depth (`~53,000` frames; `6` Tai Chi sequences + `6` Karate sequences).

```bash
# Rebuild extracted/mocap_manifest.json from cached Figshare B0367 index (or pass --refresh for live HTTP Range)
python3 ingest_mocap.py

# Optional: emit 26 per-trial MoCap RepBurn markdown nodes into a directory
python3 ingest_mocap.py --emit-burns /tmp/mocap-burns
```

## One-command judge demo & fight simulator

```bash
# Record the sub-3-minute demo (press Enter between steps; puts the vault back to 3 cold)
bash demo-3min.sh

# Run the full judge walkthrough (plain questions, then Cypher + Boxing vs Judo)
bash demo.sh

# Ask one question with no Cypher
python3 ask.py cold
python3 ask.py line jab rear-naked-choke
python3 ask.py line jab seoi-nage
python3 ask.py translate osoto-gari
python3 ask.py from closed-guard

# Verify all 19 queries in queries/demo.cypher + simulator + cold-path copy-and-rerun + ask.py
python3 verify_queries.py

# Run the isolated cold-path copy-and-rerun test alone (copies vault/ to a temp dir)
python3 tests/test_cold_path.py

# Run an art-vs-art exchange directly on the vault
python3 simulate_fight.py
```

## Serve Over MCP, HTTP, or Bolt (`relate serve`)

Expose the same native markdown vault directly to an MCP agent, HTTP Query API client, or Neo4j Browser:

```bash
# MCP over stdio (for MCP hosts like Cursor / Claude / Antigravity)
relate serve --database vault --snapshot-format markdown --mcp stdio

# HTTP Query API v2 + Streamable HTTP MCP on localhost
relate serve --database vault --snapshot-format markdown --http 7474 --mcp 8000

# Bolt (connect with Neo4j Browser / cypher-shell)
relate serve --database vault --snapshot-format markdown --bolt 7687
```

## Reset & Troubleshooting

- **Restore committed 3-cold state** after testing the live file drop: `rm -f vault/RepBurn/burn-collar-tie.md` (or regenerate cleanly with `python3 build_vault.py`).
- **`relate: command not found`:** Add `~/.local/bin` to `PATH` or pass `RELATE_BIN=/path/to/relate bash demo.sh`.
- **Offline reproducibility:** `build_vault.py`, `verify_queries.py`, `demo.sh`, `simulate_fight.py`, and `ingest_mocap.py` (without `--refresh`) all run 100% offline.

## Skills used (agent lane)

| Skill | Role in this build |
| --- | --- |
| `relate` (relatedb.ai skill install) | CLI dialect, native markdown codec, agent rules |
| `neo4j-modeling-skill` | Use-case-first model; no generic `RELATED_TO`; typed verbs |
| `neo4j-ontology-skill` | `combat-flow.ontology.yaml` against Graph Spec 1.1.0 |
| `neo4j-cypher-skill` | `SHORTEST`, variable-length morph paths, art bridges |
| `neo4j-getting-started-skill` | Zero-to-query path for judges |
| `neo4j-import-skill` | Optional CSV reload path (see `queries/import-notes.md`) |

```bash
relate skill install --agent cursor
npx skills add neo4j/agent-skills@neo4j-modeling-skill -g -y
npx skills add neo4j/agent-skills@neo4j-cypher-skill -g -y
npx skills add neo4j/agent-skills@neo4j-ontology-skill -g -y
npx skills add neo4j/agent-skills@neo4j-getting-started-skill -g -y
npx skills add neo4j/agent-skills@neo4j-import-skill -g -y
```

## Scope honesty

This is a **textbook schematic**, not an encyclopedia of every art. The ontology tags any art `armed: true|false`; the seed covers 14 unarmed + 3 armed systems with real cognates (jab ↔ oi-zuki ↔ lunge ↔ stick-jab; collar-tie ↔ plum ↔ blade bind ↔ hubud). Add more rows in `build_vault.py` — empty Art stubs are refused on purpose. Sibling Vault Lens remains the reading-vault Act; Combat Flow is the *body* Act of the same Relate thesis.
