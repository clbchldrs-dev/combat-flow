# Combat Flow — Devpost story draft

My 3 favorite books don't share this problem. On the mat they do: a jab can turn into a grab, and I needed a graph for that. Run one Cypher query on the committed vault and 3 of the 5 movements on the Jab → Rear Naked Choke line come back cold; copy one markdown burn file (`demo/burn-collar-tie.md`) into `vault/RepBurn/` and rerun — the cold list drops to 2.

## Inspiration

I train across Boxing, Wrestling, BJJ, Judo, Aikido, and Tai Chi. In class the arts are taught as separate islands. In a live exchange they are one continuous state machine. The jab that measures distance becomes a collar tie. The collar tie snaps into a front headlock. The headlock becomes a back take. The back take ends in a rear naked choke.

Coaches draw that line on a whiteboard once, then erase it. Students remember fragments. I kept asking the same questions after every session: *from here, what advances? from that strike, what grip does it become? how many hops to the finish I actually hit?* Those are graph questions. I was answering them with memory and scribbled notebooks.

Michael Hunger's pattern for Relate projects is: take a real thing, make it a graph, put the graph where the questions are. My real thing is the fight. The questions live in drill planning and post-class review. Combat Flow puts a typed Relate graph there.

## What it does

Combat Flow models martial arts as typed nodes and typed verbs:

- **Art** — unarmed and armed systems on a grappling↔striking spectrum
- **Range** — striking / clinch / ground / weapon
- **Position** — six BJJ fundamentals, plus named permutations of those
- **Movement** — jab, collar-tie, double-leg, rear naked choke…

Typed edges carry the story judges can walk:

- `PERMUTATION_OF` — a named position is a variant of one fundamental
- `OPENS_FROM` / `LEADS_TO` — a movement mutates one position into another
- `BECOMES` — a movement morphs without reset (**jab → collar-tie**)
- `TRANSLATES_TO` / `SHARES_MECHANIC` — the same mechanic under another art’s name, and the skill network that compares them
- `SETS_UP` — creates the next movement in a chain
- `TRANSITIONS_TO` — how positions proceed (pass, sweep, escape, advance)

The sample vault is Relate-native markdown (folder = label, frontmatter = properties and typed wikilink lists): **168 nodes** across **10 labels** (`18` Arts—`15` unarmed, `3` armed—`80` Movements, `29` Positions including `6` fundamentals and `7` mapped GrappleMap states, `4` Ranges, `13` Sightings including `8` optical MoCap sightings, `9` RepBurns, `6` Cadences, `5` Games including `2` open 3D MoCap benchmarks, `2` Grips, `2` Profiles) and **1,237 typed edges**. GrappleMap adds `601` poses and `1,485` transitions on top of that seed. Judges open it with one `relate` command (no Python required for the raw Cypher path) or open `explorer.html`. A coach who will not write Cypher runs `python3 ask.py cold`, `python3 ask.py line jab rear-naked-choke`, `python3 ask.py translate osoto-gari`, or `python3 ask.py from closed-guard`. `demo.sh` also walks a deterministic art-vs-art exchange (`simulate_fight.py`). Verified headline results (`19/19` queries in `queries/demo.cypher` + cold-path copy-and-rerun test passing):

| Query | Result |
| --- | --- |
| Cold-path demo (`Jab → RNC` unburned steps) | 3 of 5 cold (`Collar Tie / Jab-to-Grab`, `Rear Naked Choke`, `Take the Back`); copy `demo/burn-collar-tie.md` into `vault/RepBurn/` → drops to 2 |
| Jab becomes… | Collar Tie / Jab-to-Grab |
| Shortest morph/setup: Jab → Rear Naked Choke | Jab → Collar Tie / Jab-to-Grab → Snap Down → Take the Back → Rear Naked Choke |
| Shortest position path: Standing → Back Control | Standing → Over-Under Clinch → Side Control → Back Control (3 hops) |
| Optical MoCap grounding (`kind: mocap`) | `8` sightings linking `Kyokushin 250 Hz` (`10.1038/s41597-021-00801-5`, `26` indexed B0367 C3D trials via `ingest_mocap.py`) + `MADS 60 Hz` (`10.1016/j.imavis.2017.02.002`) to cross-art cognates |
| Cross-art combo proposals (`TRANSLATES_TO` → `SETS_UP\|BECOMES`) | Verified novel cross-art chains |
| Control-flipping reversals with cross-art cognates | 32 verified rows |
| Shortest drills: Jab → Seoi Nage | Jab → Uppercut → Underhook → Seoi Nage, and Jab → Collar Tie → Underhook → Seoi Nage |
| Fight simulator (`simulate_fight.py`, Boxing vs Judo) | Jab becomes the collar tie, the uppercut becomes the underhook, boxing has no answer from the over-under |

Ontology is declared in Neo4j Ontology Graph Spec 1.1.0 (`ontology/combat-flow.ontology.yaml`) and validated.

## How we built it

Relate v1.5.0 is the whole storage story: one binary, local markdown snapshot codec, Cypher including `SHORTEST` and variable-length paths. A small Python generator (`build_vault.py`) writes the vault deterministically from a seed list of textbook drill lines — Boxing into Wrestling into BJJ — so regenerating never drifts from the ontology.

Agent lane used the official Relate skill plus Neo4j modeling, ontology, Cypher, getting-started, and import skills so labels, verbs, and queries stay deliberate instead of a generic `RELATED_TO` soup.

## Challenges we ran into

Technique morph alone does not reach a finish. The first `BECOMES|SETS_UP` path from jab to rear naked choke returned empty until the setup chain included snap-down → take-the-back — which is the honest teaching: the grab is not the choke; the grab *sets up* the positional path that *opens* the choke. The graph forced the lesson.

Scope discipline was the other fight. GrappleMap and BJJMap already prove position-transition graphs at huge scale. Combat Flow is not competing on animation count. Its wedge is cross-range technique morph (`BECOMES`), a validated ontology, and a judge-explorable Relate vault you can query in under three minutes.

## What's next

Grow the vault from real class notes (same native markdown layout). Add escape/counter edges as first-class `TRANSITIONS_TO` with `role: counter`. Optional: `relate serve --mcp` so a training agent can ask “from half guard, what recovers closed guard?” during film review. The submission stays the graph you can run today.
