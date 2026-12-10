// Combat Flow — judge demo queries (Relate native markdown vault)
// Run with:
//   relate --snapshot-format markdown --markdown-body-properties text \
//     --database vault --mode table "<paste one statement>"

// 1) Cold-path demo: unburned movements on the 5-move Jab → Rear Naked Choke line
//    Committed vault returns 3: Collar Tie / Jab-to-Grab, Rear Naked Choke, Take the Back.
//    Copy demo/burn-collar-tie.md into vault/RepBurn/ and rerun -> drops to 2.
MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'})
UNWIND nodes(p) AS step
WITH step
WHERE step:Movement
  AND NOT EXISTS { MATCH (:Profile {key:'caleb-signature'})-[:PRACTICES]->(step) }
  AND NOT EXISTS { MATCH (:RepBurn)-[:OF_MOVEMENT]->(step) }
RETURN step.title AS cold
ORDER BY cold;

// 2) Edge case: a jab becomes a grab
MATCH (j:Movement {key:'jab'})-[:BECOMES]->(g:Movement)
RETURN j.title AS from, g.title AS becomes;

// 2b) Edge case: a kick becomes uchi-mata when they grab the leg
MATCH (k:Movement)-[:BECOMES]->(u:Movement {key:'uchi-mata'})
RETURN k.title AS kick, u.title AS becomes;

// 3) Six fundamental positions (BJJ basis)
MATCH (p:Position {fundamental:true})
RETURN p.rank AS rank, p.title AS fundamental
ORDER BY rank;

// 4) Positions as permutations of the six
MATCH (p:Position)-[:PERMUTATION_OF]->(f:Position {fundamental:true})
RETURN f.rank AS rank, f.title AS fundamental, collect(p.title) AS permutations
ORDER BY rank;

// 5) Movements mutate positions (pre → post)
MATCH (m:Movement)-[:OPENS_FROM]->(a:Position), (m)-[:LEADS_TO]->(b:Position)
WHERE a.key <> b.key
RETURN m.title AS movement, a.title AS from_pos, b.title AS to_pos
ORDER BY movement
LIMIT 12;

// 6) Cross-art translations (same mechanic, different name)
MATCH (a:Movement)-[:TRANSLATES_TO]->(b:Movement)
RETURN a.title AS movement, b.title AS translation
ORDER BY movement;

// 7) Jab → … → Rear Naked Choke (morph + setup skill path)
MATCH p = SHORTEST 1 (j:Movement {key:'jab'})-[:BECOMES|SETS_UP|BUILDS_ON*1..10]->(r:Movement {key:'rear-naked-choke'})
RETURN [n IN nodes(p) | n.title] AS line;

// 8) Standing → Back Control (positional proceed graph)
MATCH p = SHORTEST 1 (s:Position {key:'standing'})-[:TRANSITIONS_TO*]->(b:Position {key:'back-control'})
RETURN [n IN nodes(p) | n.title] AS line, length(p) AS hops;

// 9) How arts relate through shared translations
MATCH (a1:Art)<-[:IN_ART]-(m1)-[:TRANSLATES_TO]-(m2)-[:IN_ART]->(a2:Art)
WHERE a1.key < a2.key
RETURN a1.title AS art_a, a2.title AS art_b, count(*) AS shared_translations
ORDER BY shared_translations DESC;

// 10) Skill network: compare movements that share a mechanic
MATCH (a:Movement)-[:SHARES_MECHANIC]->(b:Movement)
WHERE a.mechanic = b.mechanic AND a.key < b.key
RETURN a.mechanic AS mechanic, a.title AS m1, b.title AS m2
ORDER BY mechanic, m1;

// 11) What opens from Closed Guard?
MATCH (m:Movement)-[:OPENS_FROM]->(g:Position {key:'closed-guard'})
RETURN m.title AS movement, m.role AS role, m.mechanic AS mechanic
ORDER BY movement;

// 12) Bridge positions (high fan-in + fan-out)
MATCH (p:Position)
OPTIONAL MATCH (a)-[:TRANSITIONS_TO]->(p)
OPTIONAL MATCH (p)-[:TRANSITIONS_TO]->(b)
RETURN p.title AS position, p.fundamental AS fundamental,
       count(DISTINCT a) AS in_deg, count(DISTINCT b) AS out_deg
ORDER BY in_deg + out_deg DESC
LIMIT 6;

// 13) Unarmed vs armed arts in the seed
MATCH (a:Art)
RETURN a.armed AS armed, collect(a.title) AS arts
ORDER BY armed;

// 14) Unarmed ↔ armed cognates
MATCH (u:Art {armed:false})<-[:IN_ART]-(m1)-[:TRANSLATES_TO]-(m2)-[:IN_ART]->(w:Art {armed:true})
RETURN DISTINCT u.title AS unarmed, m1.title AS movement,
       m2.title AS armed_cognate, w.title AS armed_art
ORDER BY unarmed
LIMIT 15;

// 15) Cross-art combos: a move's other-art name already chains into something
//     this move does not. Proposals — not stored class notes.
//     60 rows on the seeded vault.
MATCH (mine:Movement)-[:TRANSLATES_TO]->(look:Movement)-[:SETS_UP|BECOMES]->(next:Movement)
WHERE next.key <> mine.key
  AND NOT (mine)-[:SETS_UP|INVITES|BECOMES]->(next)
  AND mine.mechanic <> next.mechanic
MATCH (mine)-[:OPENS_FROM]->(src:Position)
WITH mine, look, next, collect(DISTINCT src.title) AS from_pos
RETURN mine.title AS yours, look.title AS looks_like, next.title AS then_do, from_pos
ORDER BY yours, then_do;

// 16) Reversals from a position, plus the other-art move that flips control the same way.
//     32 rows on the seeded vault.
MATCH (src:Position)<-[:OPENS_FROM]-(m:Movement)-[:LEADS_TO]->(dst:Position)
WHERE src.control IN ['advantage-bottom', 'contested', 'defensive', 'neutral']
  AND dst.control = 'advantage-top'
  AND src.key <> dst.key
  AND m.role IN ['sweep', 'escape', 'takedown']
MATCH (m)-[:TRANSLATES_TO]-(look:Movement)
WHERE look.key <> m.key AND look.role IN ['sweep', 'escape', 'takedown']
WITH src, m, collect(DISTINCT dst.title) AS lands, collect(DISTINCT look.title) AS also_works_as
RETURN src.title AS from_pos, m.title AS reversal, lands, also_works_as
ORDER BY from_pos, reversal;

// 17) Which games a move fits, and from which position.
//     kind=social is the only count of commonness. curriculum and stated are documented paths.
//     An agent that can read a post adds one Sighting: kind 'social', source the post URL,
//     OF_MOVE, FROM_POSITION, IN_GAME. This vault has zero social sightings.
MATCH (s:Sighting)-[:OF_MOVE]->(m:Movement {key:'omoplata'})
MATCH (s)-[:FROM_POSITION]->(p:Position)
MATCH (s)-[:IN_GAME]->(g:Game)
RETURN m.title AS move, p.title AS from_pos, g.title AS game, s.kind AS kind, count(s) AS n
ORDER BY game;

// 18) Optical MoCap grounding: movements backed by 3D MoCap datasets (Szczesna 2021, MADS 2017)
//     and their cross-art cognates.
MATCH (s:Sighting {kind:'mocap'})-[:OF_MOVE]->(m:Movement)
MATCH (s)-[:IN_GAME]->(g:Game)
OPTIONAL MATCH (m)-[:TRANSLATES_TO]-(c:Movement)
RETURN g.title AS dataset, m.title AS movement, collect(DISTINCT c.title) AS cognates
ORDER BY dataset, movement;
