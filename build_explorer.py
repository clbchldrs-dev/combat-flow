#!/usr/bin/env python3
"""Build a self-contained, zero-dependency interactive HTML graph explorer from the Relate vault.

Usage:
  python3 build_explorer.py   # writes explorer.html (open in any browser, zero server required)
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "vault"
OUT = ROOT / "explorer.html"
RELATE = shutil.which("relate") or str(Path.home() / ".local" / "bin" / "relate")


def query(cypher: str) -> list[dict]:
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
            cypher,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    rows: list[dict] = []
    for line in proc.stdout.splitlines():
        if line.startswith("{"):
            obj = json.loads(line)
            if "error" not in obj and "rowCap" not in obj:
                rows.append(obj)
    return rows


def _titles(value) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not item or item in seen:
            continue
        seen.add(item)
        out.append(item)
    return out


def main() -> int:
    nodes = query(
        "MATCH (n) WHERE labels(n)[0] IN ['Art','Position','Movement','Range'] "
        "RETURN labels(n)[0] AS label, n.key AS key, n.title AS title, "
        "n.role AS role, n.fundamental AS fundamental, n.mapped AS mapped, n.rank AS rank, "
        "n.family AS family, n.armed AS armed, n.control AS control, n.mechanic AS mechanic"
    )
    edges = query(
        "MATCH (a)-[r]->(b) "
        "WHERE labels(a)[0] IN ['Art','Position','Movement','Range'] "
        "AND labels(b)[0] IN ['Art','Position','Movement','Range'] "
        "AND type(r) IN ['BECOMES','SETS_UP','TRANSLATES_TO','PERMUTATION_OF','OPENS_FROM','LEADS_TO','TRANSITIONS_TO','IN_ART'] "
        "RETURN a.key AS source, b.key AS target, type(r) AS rel"
    )
    machine = query(
        "MATCH (a:GrapplePose)-[:ALIGNS_WITH]->(pa:Position) "
        "MATCH (m:GrappleMove)-[:FROM_POSE]->(a) "
        "MATCH (m)-[:TO_POSE]->(b:GrapplePose)-[:ALIGNS_WITH]->(pb:Position) "
        "WHERE pa.key <> pb.key "
        "RETURN pa.key AS source, pb.key AS target, 'GRAPPLE' AS rel, "
        "count(DISTINCT m) AS n, collect(DISTINCT m.title) AS via"
    )
    for edge in machine:
        edge["via"] = _titles(edge.get("via"))
        edge["n"] = len(edge["via"])
    edges.extend(machine)
    stay_rows = query(
        "MATCH (m:GrappleMove)-[:FROM_POSE]->(:GrapplePose)-[:ALIGNS_WITH]->(p:Position) "
        "MATCH (m)-[:TO_POSE]->(:GrapplePose)-[:ALIGNS_WITH]->(p) "
        "RETURN p.key AS key, collect(DISTINCT m.title) AS titles"
    )
    stays = {row["key"]: _titles(row.get("titles")) for row in stay_rows}
    touch: dict[str, set[str]] = {key: set(titles) for key, titles in stays.items()}
    for edge in machine:
        touch.setdefault(edge["source"], set()).update(edge["via"])
        touch.setdefault(edge["target"], set()).update(edge["via"])
    counts = {key: len(titles) for key, titles in touch.items()}
    cross_n = query(
        "MATCH (m:GrappleMove)-[:FROM_POSE]->(:GrapplePose)-[:ALIGNS_WITH]->(pa:Position) "
        "MATCH (m)-[:TO_POSE]->(:GrapplePose)-[:ALIGNS_WITH]->(pb:Position) "
        "WHERE pa.key <> pb.key RETURN count(DISTINCT m) AS n"
    )[0]["n"]
    stay_n = query(
        "MATCH (m:GrappleMove)-[:FROM_POSE]->(:GrapplePose)-[:ALIGNS_WITH]->(p:Position) "
        "MATCH (m)-[:TO_POSE]->(:GrapplePose)-[:ALIGNS_WITH]->(p) "
        "RETURN count(DISTINCT m) AS n"
    )[0]["n"]
    graph_json = json.dumps(
        {
            "nodes": nodes,
            "edges": edges,
            "stays": stays,
            "counts": counts,
            "meta": {"positions": len(counts), "cross": cross_n, "stays": stay_n},
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")


    page = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Combat Flow — Grappling map</title>
<style>
  :root { --bg:#0b0f17; --panel:#121826; --border:#253047; --text:#e5ecf6; --muted:#8fa1bd; --accent:#5eead4; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,sans-serif; -webkit-font-smoothing:antialiased; background:var(--bg); color:var(--text); display:grid; grid-template-columns:340px 1fr; height:100vh; overflow:hidden; }
  aside { background:var(--panel); border-right:1px solid var(--border); padding:16px; display:flex; flex-direction:column; gap:12px; min-height:0; overflow:auto; }
  h1 { margin:0; font-size:18px; }
  h2 { margin:0; font-size:11px; letter-spacing:0.08em; text-transform:uppercase; color:var(--muted); font-weight:600; }
  .sub { color:var(--muted); font-size:12px; line-height:1.45; }
  .row { display:flex; gap:6px; }
  .row button { flex:1; }
  button, .chip { background:#1b2436; color:var(--text); border:1px solid var(--border); border-radius:999px; padding:5px 10px; cursor:pointer; font-size:12px; }
  button.block { border-radius:8px; padding:8px 10px; width:100%; text-align:left; font-size:13px; }
  button:hover, button.active, .chip.active { border-color:var(--accent); background:#1d333b; }
  .chips { display:flex; flex-wrap:wrap; gap:6px; }
  .num { font-variant-numeric:tabular-nums; color:var(--muted); }
  input[type="search"] { width:100%; padding:8px 10px; border-radius:8px; border:1px solid var(--border); background:#0d1320; color:var(--text); font-size:13px; }
  .arts { display:grid; grid-template-columns:1fr 1fr; gap:2px 8px; }
  .arts label { display:flex; align-items:center; gap:6px; font-size:12px; padding:3px 2px; cursor:pointer; min-width:0; }
  .arts label span:nth-child(3) { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .swatch { width:9px; height:9px; border-radius:50%; flex:none; }
  details summary { cursor:pointer; color:var(--muted); font-size:12px; }
  details .btn-group { display:flex; flex-direction:column; gap:6px; margin-top:8px; }
  #info { border-top:1px solid var(--border); padding-top:10px; font-size:12px; line-height:1.45; color:var(--muted); }
  #info strong { color:var(--text); }
  main { position:relative; min-width:0; }
  canvas { width:100%; height:100%; display:block; cursor:grab; }
  canvas:active { cursor:grabbing; }
  .legend { position:absolute; bottom:12px; left:12px; background:rgba(18,24,38,0.92); border:1px solid var(--border); border-radius:8px; padding:8px 12px; font-size:12px; display:flex; gap:12px; flex-wrap:wrap; max-width:calc(100% - 24px); }
  .dot { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:5px; }
</style>
</head>
<body>
<aside>
  <div>
    <h1>Combat Flow</h1>
    <div class="sub">Every GrappleMap technique that stays in a position or leaves it. Check an art to lay that art's movements on the same positions.</div>
  </div>
  <input id="search" type="search" placeholder="Search a position or movement" />
  <div>
    <h2>Positions</h2>
    <div class="chips" id="positions"></div>
  </div>
  <div>
    <h2>Overlay an art</h2>
    <div class="row">
      <button type="button" id="arts-grapple">Grappling arts</button>
      <button type="button" id="arts-none">Overlays off</button>
    </div>
    <div class="arts" id="arts"></div>
  </div>
  <details id="demo">
    <summary>Demo lines</summary>
    <div class="btn-group">
      <button class="block" data-view="jab_rnc">Jab to rear naked choke</button>
      <button class="block" data-view="becomes">Punch becomes grab</button>
      <button class="block" data-view="fundamentals">Six fundamentals</button>
      <button class="block" data-view="cognates">Unarmed and armed</button>
    </div>
  </details>
  <div id="stats" class="sub"></div>
  <div id="info">Click a position. The list is every technique that stays there or leaves it.</div>
</aside>
<main>
  <canvas id="cv"></canvas>
  <div class="legend" id="legend"></div>
</main>
<script>
const RAW = __GRAPH__;
const nodeMap = new Map(RAW.nodes.map(n => [n.key, n]));
const grapplePos = new Set(Object.keys(RAW.counts));
const ART_ORDER = ['bjj','judo','wrestling','sambo','aikido','sumo','tai-chi','mma','capoeira','boxing','karate','muay-thai','lethwei','savate','tkd','kali','fencing','kendo'];
const ART_COLORS = {
  bjj:'#22d3ee', judo:'#fb923c', wrestling:'#f43f5e', sambo:'#f97316', aikido:'#c4b5fd', sumo:'#facc15',
  'tai-chi':'#86efac', mma:'#f472b6', capoeira:'#4ade80', boxing:'#fda4af', karate:'#bef264',
  'muay-thai':'#fdba74', lethwei:'#fb7185', savate:'#67e8f9', tkd:'#ddd6fe', kali:'#fde68a', fencing:'#94a3b8', kendo:'#e2e8f0'
};
const POS_COLORS = { Fundamental:'#f59e0b', Position:'#38bdf8', Mapped:'#e879f9' };
const artsOf = new Map();
const posOf = new Map();
for (const e of RAW.edges) {
  if (e.rel === 'IN_ART') {
    if (!artsOf.has(e.source)) artsOf.set(e.source, []);
    artsOf.get(e.source).push(e.target);
  } else if (e.rel === 'OPENS_FROM' || e.rel === 'LEADS_TO') {
    if (!posOf.has(e.source)) posOf.set(e.source, {opens:[], leads:[]});
    posOf.get(e.source)[e.rel === 'OPENS_FROM' ? 'opens' : 'leads'].push(e.target);
  }
}
const state = { focus:null, arts:new Set(), demo:null, badges:{} };
const cv = document.getElementById('cv');
const ctx = cv.getContext('2d');
let W = 0, H = 0, nodes = [], edges = [], selected = null, dragging = null, down = null;
let restLen = 260, springK = 0.002, repulse = 1.6;

function resize() {
  W = cv.width = cv.parentElement.clientWidth;
  H = cv.height = cv.parentElement.clientHeight;
}
window.addEventListener('resize', resize);
resize();

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
}
function artIndex(key) {
  const i = ART_ORDER.indexOf(key);
  return i < 0 ? 99 : i;
}
function nodeKind(n) {
  if (!n) return '';
  if (n.label === 'Position' && n.mapped) return 'Mapped';
  if (n.fundamental) return 'Fundamental';
  return n.label;
}
function kindLabel(n) {
  const k = nodeKind(n);
  if (k === 'Fundamental') return 'Fundamental';
  if (k === 'Mapped') return 'Mapped state';
  return n.label;
}

function paintChrome() {
  document.querySelectorAll('#positions button').forEach(b => {
    const on = !state.demo && ((b.dataset.key || '') === (state.focus || ''));
    b.classList.toggle('active', on);
  });
  document.querySelectorAll('#arts input').forEach(input => { input.checked = state.arts.has(input.value); });
  document.querySelectorAll('#demo button').forEach(b => b.classList.toggle('active', b.dataset.view === state.demo));
}

function paintLegend() {
  const parts = [];
  const seen = new Set();
  for (const n of nodes) {
    if (n.label !== 'Position') continue;
    const kind = nodeKind(n);
    if (seen.has(kind)) continue;
    seen.add(kind);
    const name = kind === 'Fundamental' ? 'Fundamental' : kind === 'Mapped' ? 'Mapped state' : 'Position';
    parts.push(`<span><span class="dot" style="background:${POS_COLORS[kind] || POS_COLORS.Position}"></span>${name}</span>`);
  }
  const artSeen = new Set();
  for (const n of nodes) {
    if (!n.overlay || artSeen.has(n.art)) continue;
    artSeen.add(n.art);
    const title = nodeMap.get(n.art)?.title || n.art;
    parts.push(`<span><span class="dot" style="background:${n.color}"></span>${esc(title)}</span>`);
  }
  if (edges.some(e => e.rel === 'GRAPPLE')) parts.push('<span style="color:#cbd5e1">&#9473; Grappling technique</span>');
  if (edges.some(e => e.rel === 'TRANSLATES_TO')) parts.push('<span style="color:#2dd4bf">&#9473; Parallel</span>');
  if (edges.some(e => e.rel === 'BECOMES')) parts.push('<span style="color:#f43f5e">&#9473; Becomes</span>');
  if (edges.some(e => e.rel === 'SETS_UP')) parts.push('<span style="color:#fbbf24">&#9473; Sets up</span>');
  if (Object.keys(state.badges).length) parts.push('<span style="color:#5eead4">&#9679; More from the overlay</span>');
  document.getElementById('legend').innerHTML = parts.join('');
}

function demoEdges(view) {
  if (view === 'jab_rnc') {
    const line = new Set(['jab','collar-tie','snap-down','take-the-back','rear-naked-choke','standing','collar-tie-clinch','back-control','boxing','wrestling','bjj']);
    return RAW.edges.filter(e => line.has(e.source) && line.has(e.target) && ['BECOMES','SETS_UP','OPENS_FROM','LEADS_TO','IN_ART'].includes(e.rel));
  }
  if (view === 'becomes') return RAW.edges.filter(e => e.rel === 'BECOMES');
  if (view === 'fundamentals') {
    return RAW.edges.filter(e => e.rel === 'PERMUTATION_OF' || (e.rel === 'TRANSITIONS_TO' && nodeMap.get(e.source)?.fundamental && nodeMap.get(e.target)?.fundamental));
  }
  const armed = new Set(RAW.nodes.filter(n => n.label === 'Art' && n.armed).map(n => n.key));
  const armedMoves = new Set(RAW.edges.filter(e => e.rel === 'IN_ART' && armed.has(e.target)).map(e => e.source));
  return RAW.edges.filter(e => (e.rel === 'TRANSLATES_TO' && (armedMoves.has(e.source) || armedMoves.has(e.target))) || (e.rel === 'IN_ART' && armed.has(e.target)));
}

function placeOverlay() {
  const groups = new Map();
  for (const n of nodes) {
    if (!n.overlay) continue;
    if (!groups.has(n.anchor)) groups.set(n.anchor, []);
    groups.get(n.anchor).push(n);
  }
  for (const [key, list] of groups) {
    const host = nodes.find(n => n.key === key && n.label === 'Position');
    if (!host) continue;
    const centered = Math.hypot(host.x - W / 2, host.y - H / 2) < 40;
    const base = centered ? -Math.PI / 2 : Math.atan2(host.y - H / 2, host.x - W / 2);
    const span = centered ? Math.PI * 1.75 : Math.min(Math.PI, Math.max(0.5, list.length * 0.18));
    list.forEach((n, i) => {
      if (n === dragging) return;
      const step = span / Math.max(1, list.length);
      const a = base + (i - (list.length - 1) / 2) * step;
      const band = i % 3;
      const dist = centered ? Math.min(W, H) * (0.14 + band * 0.07) : 96 + band * 34;
      n.x = host.x + Math.cos(a) * dist;
      n.y = host.y + Math.sin(a) * dist;
    });
  }
}

function layout(posNodes, moveItems, edgeList, mode) {
  const cx = W / 2, cy = H / 2;
  const ring = Math.min(W, H) * (state.focus ? 0.34 : 0.36);
  const positions = posNodes.map((n, i) => {
    const a = (2 * Math.PI * i) / Math.max(1, posNodes.length);
    return {
      ...n,
      badge: state.badges[n.key] || 0,
      pinned: mode === 'focus',
      x: cx + ring * Math.cos(a),
      y: cy + ring * Math.sin(a),
      vx: 0, vy: 0,
    };
  });
  if (mode === 'focus') {
    const host = positions.find(n => n.key === state.focus);
    const rest = positions.filter(n => n !== host);
    if (host) { host.x = cx; host.y = cy; }
    rest.forEach((n, i) => {
      const a = -Math.PI / 2 + (2 * Math.PI * i) / Math.max(1, rest.length);
      n.x = cx + ring * Math.cos(a);
      n.y = cy + ring * Math.sin(a);
    });
  }
  const moves = moveItems.map(item => ({
    ...nodeMap.get(item.mk),
    color: ART_COLORS[item.art] || '#94a3b8',
    art: item.art,
    pinned: true,
    overlay: true,
    anchor: item.anchor,
    x: cx, y: cy, vx: 0, vy: 0,
  }));
  nodes = [...moves, ...positions];
  const byKey = new Map();
  for (const n of nodes) if (!byKey.has(n.key)) byKey.set(n.key, n);
  edges = edgeList.map(e => ({ s: byKey.get(e.source), t: byKey.get(e.target), rel: e.rel, via: e.via, n: e.n })).filter(e => e.s && e.t);
  placeOverlay();
  const meta = RAW.meta;
  let stats = `${meta.positions} positions · ${meta.cross} change position · ${meta.stays} stay`;
  const over = moves.length + Object.values(state.badges).reduce((s, n) => s + n, 0);
  if (over) stats += ` · ${over} from other arts`;
  if (state.focus) stats = `${nodeMap.get(state.focus)?.title || state.focus} · ` + stats;
  if (mode === 'demo') stats = `Demo · ${nodes.length} nodes · ${edges.length} edges`;
  document.getElementById('stats').textContent = stats;
  paintLegend();
  restLen = mode === 'demo' ? 135 : 260;
  springK = mode === 'demo' ? 0.015 : 0.002;
  repulse = mode === 'demo' ? 0.45 : 1.6;
}

function apply() {
  paintChrome();
  state.badges = {};
  const q = document.getElementById('search').value.trim().toLowerCase();
  if (state.demo) {
    const keep = demoEdges(state.demo);
    const keys = new Set();
    keep.forEach(e => { keys.add(e.source); keys.add(e.target); });
    layout([...keys].map(k => nodeMap.get(k)).filter(Boolean), [], keep, 'demo');
    return;
  }
  let gEdges = RAW.edges.filter(e => e.rel === 'GRAPPLE');
  if (state.focus) gEdges = gEdges.filter(e => e.source === state.focus || e.target === state.focus);
  const posKeys = new Set();
  gEdges.forEach(e => { posKeys.add(e.source); posKeys.add(e.target); });
  if (state.focus) posKeys.add(state.focus);
  const groups = new Map();
  if (state.arts.size) {
    for (const [mk, arts] of artsOf) {
      const shown = arts.filter(a => state.arts.has(a)).sort((a, b) => artIndex(a) - artIndex(b));
      if (!shown.length) continue;
      const ends = posOf.get(mk);
      if (!ends) continue;
      const touched = [...ends.opens, ...ends.leads];
      const onGrapple = touched.filter(k => grapplePos.has(k));
      if (!onGrapple.length) continue;
      if (state.focus && !touched.includes(state.focus)) continue;
      const anchor = touched.includes(state.focus) ? state.focus : (ends.opens.find(k => grapplePos.has(k)) || onGrapple[0]);
      if (!groups.has(anchor)) groups.set(anchor, []);
      groups.get(anchor).push({ mk, art: shown[0], anchor });
    }
  }
  let total = 0;
  groups.forEach(list => { total += list.length; });
  const fanAll = !!state.focus || total <= 36;
  const cap = state.focus ? 80 : 12;
  const moveItems = [];
  groups.forEach((list, anchor) => {
    if (!fanAll || list.length > cap) {
      state.badges[anchor] = (state.badges[anchor] || 0) + list.length;
      return;
    }
    list.forEach(item => {
      moveItems.push(item);
      const ends = posOf.get(item.mk);
      for (const k of [...ends.opens, ...ends.leads]) {
        const node = nodeMap.get(k);
        if (node?.label !== 'Position') continue;
        if (state.focus || grapplePos.has(k)) posKeys.add(k);
      }
    });
  });
  if (q) {
    const hits = [];
    for (const n of RAW.nodes) {
      if (n.label !== 'Movement') continue;
      if (!(n.title || '').toLowerCase().includes(q) && !n.key.includes(q)) continue;
      hits.push(n);
    }
    for (const n of hits.slice(0, 12)) {
      if (moveItems.some(item => item.mk === n.key)) continue;
      const ends = posOf.get(n.key);
      if (!ends) continue;
      const anchor = (state.focus && [...ends.opens, ...ends.leads].includes(state.focus))
        ? state.focus
        : (ends.opens.find(k => posKeys.has(k) || grapplePos.has(k)) || ends.leads.find(k => grapplePos.has(k)));
      if (!anchor) continue;
      posKeys.add(anchor);
      const art = (artsOf.get(n.key) || []).slice().sort((a, b) => artIndex(a) - artIndex(b))[0] || 'bjj';
      moveItems.push({ mk: n.key, art, anchor });
    }
    for (const n of RAW.nodes) {
      if (n.label === 'Position' && ((n.title || '').toLowerCase().includes(q) || n.key.includes(q))) posKeys.add(n.key);
    }
  }
  const shown = new Set(moveItems.map(item => item.mk));
  const overEdges = [];
  for (const item of moveItems) {
    const ends = posOf.get(item.mk);
    for (const k of ends.opens) if (posKeys.has(k)) overEdges.push({ source: item.mk, target: k, rel: 'OPENS_FROM' });
    for (const k of ends.leads) if (posKeys.has(k)) overEdges.push({ source: item.mk, target: k, rel: 'LEADS_TO' });
  }
  for (const e of RAW.edges) {
    if (['TRANSLATES_TO','BECOMES','SETS_UP'].includes(e.rel) && shown.has(e.source) && shown.has(e.target)) overEdges.push(e);
  }
  const posNodes = [...posKeys].map(k => nodeMap.get(k)).filter(n => n && n.label === 'Position');
  layout(posNodes, moveItems, [...gEdges, ...overEdges], state.focus ? 'focus' : 'map');
}

function describe(n) {
  if (!n) return;
  selected = nodes.find(x => x.key === n.key) || n;
  if (n.label === 'Position' || selected.label === 'Position') {
    const key = n.key;
    const stays = RAW.stays[key] || [];
    const hops = RAW.edges.filter(e => e.rel === 'GRAPPLE' && (e.source === key || e.target === key));
    hops.sort((a, b) => (b.n || 0) - (a.n || 0));
    const blocks = [];
    if (stays.length) blocks.push(`<strong>Stays here (${stays.length})</strong><br/>${stays.map(esc).join('<br/>')}`);
    for (const e of hops) {
      const otherKey = e.source === key ? e.target : e.source;
      const dir = e.source === key ? 'To' : 'From';
      const title = nodeMap.get(otherKey)?.title || otherKey;
      blocks.push(`<strong>${dir} ${esc(title)} (${(e.via || []).length})</strong><br/>${(e.via || []).map(esc).join('<br/>')}`);
    }
    const node = nodeMap.get(key) || n;
    document.getElementById('info').innerHTML =
      `<strong>${esc(node.title)}</strong> (${kindLabel(node)})<br/>` +
      `<span class="num">${RAW.counts[key] || 0} techniques on this position.</span><br/><br/>` +
      blocks.join('<br/><br/>');
    return;
  }
  if (n.label === 'Movement') {
    const arts = (artsOf.get(n.key) || []).map(k => nodeMap.get(k)?.title || k);
    const opens = (posOf.get(n.key)?.opens || []).map(k => nodeMap.get(k)?.title || k);
    const leads = (posOf.get(n.key)?.leads || []).map(k => nodeMap.get(k)?.title || k);
    const linkNames = (rel) => RAW.edges.filter(e => e.rel === rel && (e.source === n.key || e.target === n.key)).map(e => {
      const incoming = e.target === n.key;
      const other = incoming ? e.source : e.target;
      return `${incoming ? '← ' : '→ '}${nodeMap.get(other)?.title || other}`;
    });
    const parallels = linkNames('TRANSLATES_TO');
    const becomes = linkNames('BECOMES');
    const setups = linkNames('SETS_UP');
    document.getElementById('info').innerHTML =
      `<strong>${esc(n.title)}</strong> (${esc(arts.join(', ') || n.label)})` +
      (opens.length ? `<br/><br/><strong>Opens from</strong><br/>${opens.map(esc).join('<br/>')}` : '') +
      (leads.length ? `<br/><br/><strong>Leads to</strong><br/>${leads.map(esc).join('<br/>')}` : '') +
      (becomes.length ? `<br/><br/><strong>Becomes</strong><br/>${becomes.map(esc).join('<br/>')}` : '') +
      (setups.length ? `<br/><br/><strong>Sets up</strong><br/>${setups.map(esc).join('<br/>')}` : '') +
      (parallels.length ? `<br/><br/><strong>Parallel</strong><br/>${parallels.map(esc).join('<br/>')}` : '');
  }
}

function showMap() {
  state.focus = null;
  state.demo = null;
  apply();
  selected = null;
  document.getElementById('info').textContent = 'Click a position. The list is every technique that stays there or leaves it.';
}

function setFocus(key) {
  state.focus = key;
  state.demo = null;
  apply();
  describe(nodeMap.get(key));
}

function step() {
  const simulate = state.demo || !state.focus;
  if (simulate && nodes.length <= 160) {
    const k = 120;
    for (let i = 0; i < nodes.length; i++) {
      if (nodes[i].pinned) continue;
      for (let j = i + 1; j < nodes.length; j++) {
        if (nodes[j].pinned) continue;
        const dx = nodes[j].x - nodes[i].x, dy = nodes[j].y - nodes[i].y;
        const d = Math.hypot(dx, dy) || 1;
        const f = (k * k) / (d * d) * repulse;
        nodes[i].vx -= (dx / d) * f; nodes[i].vy -= (dy / d) * f;
        nodes[j].vx += (dx / d) * f; nodes[j].vy += (dy / d) * f;
      }
    }
    for (const e of edges) {
      if (!e.s || !e.t || e.s.pinned || e.t.pinned) continue;
      if (!state.demo && e.rel !== 'GRAPPLE') continue;
      const dx = e.t.x - e.s.x, dy = e.t.y - e.s.y;
      const d = Math.hypot(dx, dy) || 1;
      const f = (d - restLen) * springK;
      e.s.vx += (dx / d) * f; e.s.vy += (dy / d) * f;
      e.t.vx -= (dx / d) * f; e.t.vy -= (dy / d) * f;
    }
    for (const n of nodes) {
      if (n.pinned || n === dragging) continue;
      n.vx = (n.vx + (W / 2 - n.x) * 0.002) * 0.85;
      n.vy = (n.vy + (H / 2 - n.y) * 0.002) * 0.85;
      n.x = Math.max(48, Math.min(W - 48, n.x + n.vx));
      n.y = Math.max(48, Math.min(H - 48, n.y + n.vy));
    }
  }
  if (!state.demo) placeOverlay();
  draw();
  requestAnimationFrame(step);
}

function draw() {
  ctx.clearRect(0, 0, W, H);
  ctx.textAlign = 'left';
  ctx.font = '12px system-ui, sans-serif';
  const paintEdges = [...edges].sort((a, b) => (a.rel === 'BECOMES' || a.rel === 'SETS_UP' ? 1 : 0) - (b.rel === 'BECOMES' || b.rel === 'SETS_UP' ? 1 : 0));
  for (const e of paintEdges) {
    if (!e.s || !e.t) continue;
    if (e.rel === 'GRAPPLE') {
      ctx.globalAlpha = 0.8;
      ctx.strokeStyle = '#cbd5e1';
      ctx.lineWidth = Math.min(7, 1.4 + (e.n || 1) / 5);
    } else if (e.rel === 'TRANSLATES_TO') {
      ctx.globalAlpha = 0.95;
      ctx.strokeStyle = '#2dd4bf';
      ctx.lineWidth = 2;
    } else if (e.rel === 'OPENS_FROM' || e.rel === 'LEADS_TO') {
      ctx.globalAlpha = 0.55;
      ctx.strokeStyle = (e.s.overlay ? e.s.color : e.t.color) || '#94a3b8';
      ctx.lineWidth = 1.2;
    } else if (e.rel === 'BECOMES') {
      ctx.globalAlpha = 0.95;
      ctx.strokeStyle = '#f43f5e';
      ctx.lineWidth = (e.s.key === 'jab' && e.t.key === 'collar-tie') ? 3.4 : 2.2;
    } else if (e.rel === 'SETS_UP') {
      ctx.globalAlpha = 0.95;
      ctx.strokeStyle = '#fbbf24';
      ctx.lineWidth = (e.s.key === 'teep' && e.t.key === 'single-leg') ? 3.4 : 2.2;
    } else {
      ctx.globalAlpha = 0.45;
      ctx.strokeStyle = '#64748b';
      ctx.lineWidth = 1.2;
    }
    ctx.beginPath();
    ctx.moveTo(e.s.x, e.s.y);
    ctx.lineTo(e.t.x, e.t.y);
    ctx.stroke();
    const story = (e.rel === 'BECOMES' && e.s.key === 'jab' && e.t.key === 'collar-tie')
      || (e.rel === 'SETS_UP' && e.s.key === 'teep' && e.t.key === 'single-leg');
    if (story) {
      ctx.globalAlpha = 1;
      ctx.fillStyle = e.rel === 'BECOMES' ? '#f43f5e' : '#fbbf24';
      ctx.font = '12px system-ui, sans-serif';
      const lx = e.s.x + (e.t.x - e.s.x) * 0.42;
      const ly = e.s.y + (e.t.y - e.s.y) * 0.42;
      ctx.fillText(e.rel === 'BECOMES' ? 'becomes a grab' : 'sets up', lx + 6, ly - 6);
    }
  }
  ctx.globalAlpha = 1;
  const ordered = [...nodes.filter(n => n.label !== 'Position'), ...nodes.filter(n => n.label === 'Position')];
  const labelMoves = nodes.filter(n => n.overlay).length <= 40;
  for (const n of ordered) {
    const kind = nodeKind(n);
    const col = n.overlay ? n.color : (POS_COLORS[kind] || '#94a3b8');
    const rad = n.overlay ? 5 : (kind === 'Fundamental' ? 16 : (n.label === 'Position' ? 12 : 7));
    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.arc(n.x, n.y, rad, 0, Math.PI * 2);
    ctx.fill();
    if (n.label === 'Position' || n === selected) {
      ctx.strokeStyle = '#f8fafc';
      ctx.lineWidth = n.overlay ? 1.5 : 2;
      ctx.stroke();
    }
    if (n.label === 'Position' || n === selected || (n.overlay && labelMoves)) {
      ctx.fillStyle = '#f8fafc';
      ctx.fillText(n.title || n.key, n.x + rad + 6, n.y + 4);
    }
    if (n.badge) {
      ctx.beginPath();
      ctx.arc(n.x + 16, n.y - 16, 10, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(11,15,23,0.94)';
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = '#5eead4';
      ctx.stroke();
      ctx.fillStyle = '#5eead4';
      ctx.font = '10px system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(String(n.badge), n.x + 16, n.y - 12);
      ctx.textAlign = 'left';
      ctx.font = '12px system-ui, sans-serif';
    }
  }
}

function hit(x, y) {
  return [...nodes].reverse().find(n => Math.hypot(n.x - x, n.y - y) < (n.label === 'Position' ? 16 : 12)) || null;
}

cv.addEventListener('mousedown', e => {
  const r = cv.getBoundingClientRect();
  const x = e.clientX - r.left, y = e.clientY - r.top;
  const n = hit(x, y);
  down = n ? { key: n.key, label: n.label, x, y } : null;
  dragging = n;
  if (n) describe(n);
});
cv.addEventListener('mousemove', e => {
  if (!dragging) return;
  const r = cv.getBoundingClientRect();
  dragging.x = e.clientX - r.left;
  dragging.y = e.clientY - r.top;
});
window.addEventListener('mouseup', e => {
  if (down && dragging) {
    const r = cv.getBoundingClientRect();
    const moved = Math.hypot((e.clientX - r.left) - down.x, (e.clientY - r.top) - down.y);
    const key = down.key, label = down.label;
    dragging = null;
    down = null;
    if (moved < 5 && label === 'Position' && !state.demo) setFocus(key);
    return;
  }
  dragging = null;
  down = null;
});

function buildNav() {
  const box = document.getElementById('positions');
  const all = document.createElement('button');
  all.type = 'button';
  all.textContent = 'All positions';
  all.dataset.key = '';
  all.addEventListener('click', showMap);
  box.appendChild(all);
  const positions = Object.keys(RAW.counts).map(k => nodeMap.get(k)).filter(Boolean);
  positions.sort((a, b) => {
    const ra = a.fundamental ? 0 : a.mapped ? 2 : 1;
    const rb = b.fundamental ? 0 : b.mapped ? 2 : 1;
    if (ra !== rb) return ra - rb;
    return (a.rank || 99) - (b.rank || 99) || String(a.title).localeCompare(String(b.title));
  });
  for (const n of positions) {
    const b = document.createElement('button');
    b.type = 'button';
    b.dataset.key = n.key;
    b.innerHTML = `${esc(n.title)} <span class="num">${RAW.counts[n.key]}</span>`;
    b.addEventListener('click', () => setFocus(n.key));
    box.appendChild(b);
  }
    const arts = RAW.nodes.filter(n => n.label === 'Art').slice().sort((a, b) => artIndex(a.key) - artIndex(b.key) || String(a.title).localeCompare(String(b.title)));
  const artBox = document.getElementById('arts');
  for (const art of arts) {
    let count = 0;
    for (const [mk, list] of artsOf) {
      if (!list.includes(art.key)) continue;
      const ends = posOf.get(mk);
      if (!ends) continue;
      if ([...ends.opens, ...ends.leads].some(k => grapplePos.has(k))) count += 1;
    }
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.value = art.key;
    const swatch = document.createElement('span');
    swatch.className = 'swatch';
    swatch.style.background = ART_COLORS[art.key] || '#94a3b8';
    const name = document.createElement('span');
    name.textContent = art.title;
    const num = document.createElement('span');
    num.className = 'num';
    num.textContent = String(count);
    label.title = art.title;
    label.append(input, swatch, name, num);
    input.addEventListener('change', () => {
      if (input.checked) state.arts.add(art.key);
      else state.arts.delete(art.key);
      state.demo = null;
      apply();
    });
    artBox.appendChild(label);
  }
  document.getElementById('arts-grapple').addEventListener('click', () => {
    state.arts = new Set(['bjj','judo','wrestling','sambo','mma']);
    state.demo = null;
    apply();
  });
  document.getElementById('arts-none').addEventListener('click', () => {
    state.arts.clear();
    apply();
  });
  document.querySelectorAll('#demo button').forEach(btn => {
    btn.addEventListener('click', () => {
      state.demo = btn.dataset.view;
      state.focus = null;
      apply();
    });
  });
  document.getElementById('search').addEventListener('input', () => apply());
  window.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const search = document.getElementById('search');
    if (document.activeElement === search && search.value) {
      search.value = '';
      apply();
      return;
    }
    showMap();
  });
}

buildNav();
apply();
step();
</script>
</body>
</html>
"""
    html = page.replace("__GRAPH__", graph_json)
    OUT.write_text(html, encoding="utf-8")
    print(
        f"Wrote {OUT} ({OUT.stat().st_size:,} bytes; {len(nodes)} nodes, {len(edges)} edges; "
        f"{cross_n} cross, {stay_n} stay)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
