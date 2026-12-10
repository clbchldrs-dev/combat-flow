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


def main() -> int:
    nodes = query(
        "MATCH (n) WHERE labels(n)[0] IN ['Art','Position','Movement','Range'] "
        "RETURN labels(n)[0] AS label, n.key AS key, n.title AS title, "
        "n.role AS role, n.fundamental AS fundamental, n.armed AS armed, n.control AS control, n.mechanic AS mechanic"
    )
    edges = query(
        "MATCH (a)-[r]->(b) "
        "WHERE labels(a)[0] IN ['Art','Position','Movement','Range'] "
        "AND labels(b)[0] IN ['Art','Position','Movement','Range'] "
        "AND type(r) IN ['BECOMES','SETS_UP','TRANSLATES_TO','PERMUTATION_OF','OPENS_FROM','LEADS_TO','TRANSITIONS_TO','IN_ART'] "
        "RETURN a.key AS source, b.key AS target, type(r) AS rel"
    )
    poses = query(
        "MATCH (n:GrapplePose) "
        "RETURN 'GrapplePose' AS label, n.key AS key, n.title AS title, n.family AS family"
    )
    links = query(
        "MATCH (m:GrappleMove)-[:FROM_POSE]->(a:GrapplePose), "
        "(m)-[:TO_POSE]->(b:GrapplePose) "
        "RETURN a.key AS source, b.key AS target, 'GRAPPLE' AS rel, m.title AS via"
    )
    aligns = query(
        "MATCH (a:GrapplePose)-[:ALIGNS_WITH]->(b:Position) "
        "RETURN a.key AS source, b.key AS target, 'ALIGNS' AS rel"
    )
    nodes.extend(poses)
    edges.extend(links)
    edges.extend(aligns)
    graph_json = json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False)

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Combat Flow — Interactive Relate Graph Explorer</title>
<style>
  :root {{ --bg:#0b0f17; --panel:#121826; --border:#253047; --text:#e5ecf6; --muted:#8fa1bd; --accent:#5eead4; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); display:grid; grid-template-columns:300px 1fr; height:100vh; overflow:hidden; }}
  aside {{ background:var(--panel); border-right:1px solid var(--border); padding:16px; display:flex; flex-direction:column; gap:12px; overflow-y:auto; }}
  h1 {{ margin:0; font-size:18px; letter-spacing:0.2px; }}
  .sub {{ color:var(--muted); font-size:12px; line-height:1.4; }}
  .btn-group {{ display:flex; flex-direction:column; gap:6px; }}
  button {{ background:#1b2436; color:var(--text); border:1px solid var(--border); border-radius:6px; padding:8px 10px; text-align:left; cursor:pointer; font-size:13px; }}
  button:hover, button.active {{ border-color:var(--accent); background:#1d333b; }}
  input {{ width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--border); background:#0d1320; color:var(--text); font-size:13px; }}
  #info {{ border-top:1px solid var(--border); padding-top:10px; font-size:12px; line-height:1.5; color:var(--muted); }}
  #info strong {{ color:var(--text); }}
  main {{ position:relative; }}
  canvas {{ width:100%; height:100%; display:block; cursor:grab; }}
  canvas:active {{ cursor:grabbing; }}
  .legend {{ position:absolute; bottom:12px; left:12px; background:rgba(18,24,38,0.92); border:1px solid var(--border); border-radius:8px; padding:8px 12px; font-size:12px; display:flex; gap:12px; flex-wrap:wrap; }}
  .dot {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:5px; }}
</style>
</head>
<body>
<aside>
  <div>
    <h1>Combat Flow</h1>
    <div class="sub">GrappleMap, public domain: 591 poses linked by 1,246 transitions.<br/>The jab line is one drill inside that map.</div>
  </div>
  <input id="search" placeholder="Search node (e.g. jab, uchi-mata, mount)..." />
  <div class="btn-group">
    <button class="active" data-view="grapple">GrappleMap — every published pose</button>
    <button data-view="jab_rnc">1. Jab &rarr; Rear Naked Choke</button>
    <button data-view="becomes">2. BECOMES Morphs (Punch &rarr; Grab)</button>
    <button data-view="fundamentals">3. Six Fundamentals + Permutations</button>
    <button data-view="cognates">4. Unarmed &harr; Armed Cognates</button>
    <button data-view="positions">5. Position State Machine</button>
  </div>
  <div id="stats" class="sub"></div>
  <div id="info">Click any node to inspect its typed edges and properties.</div>
</aside>
<main>
  <canvas id="cv"></canvas>
  <div class="legend" id="legend"></div>
</main>
<script>
const RAW = {graph_json};
const nodeMap = new Map(RAW.nodes.map(n => [n.key, n]));
const COLORS = {{ Position:'#38bdf8', Fundamental:'#f59e0b', Movement:'#a78bfa', Art:'#34d399', Range:'#fb7185', GrapplePose:'#94a3b8' }};
const EDGE_COLORS = {{ BECOMES:'#f43f5e', TRANSLATES_TO:'#2dd4bf', PERMUTATION_OF:'#f59e0b', SETS_UP:'#cbd5e1', TRANSITIONS_TO:'#64748b', IN_ART:'#334155', OPENS_FROM:'#475569', LEADS_TO:'#38bdf8', GRAPPLE:'#cbd5e1', ALIGNS:'#38bdf8' }};
const LEGEND_NODES = {{ GrapplePose:'Grapple pose', Position:'Position', Fundamental:'Fundamental', Movement:'Movement', Art:'Art', Range:'Range' }};
const LEGEND_EDGES = {{ GRAPPLE:'GrappleMap transition', ALIGNS:'Pose aligned to position', BECOMES:'BECOMES', TRANSLATES_TO:'TRANSLATES_TO', PERMUTATION_OF:'PERMUTATION_OF', TRANSITIONS_TO:'TRANSITIONS_TO', SETS_UP:'SETS_UP', IN_ART:'IN_ART' }};

const cv = document.getElementById('cv');
const ctx = cv.getContext('2d');
let W = 0, H = 0, nodes = [], edges = [], selected = null, dragging = null;

function resize() {{
  W = cv.width = cv.parentElement.clientWidth;
  H = cv.height = cv.parentElement.clientHeight;
}}
window.addEventListener('resize', resize);
resize();

function filterView(view, q='') {{
  let keepEdges = [];
  if (view === 'jab_rnc') {{
    const line = new Set(['jab','collar-tie','snap-down','take-the-back','rear-naked-choke','standing','collar-tie-clinch','back-control','boxing','wrestling','bjj']);
    keepEdges = RAW.edges.filter(e => line.has(e.source) && line.has(e.target) && ['BECOMES','SETS_UP','OPENS_FROM','LEADS_TO','IN_ART'].includes(e.rel));
  }} else if (view === 'becomes') {{
    keepEdges = RAW.edges.filter(e => e.rel === 'BECOMES');
  }} else if (view === 'fundamentals') {{
    keepEdges = RAW.edges.filter(e => e.rel === 'PERMUTATION_OF' || (e.rel === 'TRANSITIONS_TO' && nodeMap.get(e.source)?.fundamental && nodeMap.get(e.target)?.fundamental));
  }} else if (view === 'cognates') {{
    const armed = new Set(RAW.nodes.filter(n => n.label === 'Art' && n.armed).map(n => n.key));
    const armedMoves = new Set(RAW.edges.filter(e => e.rel === 'IN_ART' && armed.has(e.target)).map(e => e.source));
    keepEdges = RAW.edges.filter(e => (e.rel === 'TRANSLATES_TO' && (armedMoves.has(e.source) || armedMoves.has(e.target))) || (e.rel === 'IN_ART' && armed.has(e.target)));
  }} else if (view === 'grapple') {{
    keepEdges = RAW.edges.filter(e => e.rel === 'GRAPPLE' || e.rel === 'ALIGNS');
  }} else {{
    keepEdges = RAW.edges.filter(e => e.rel === 'TRANSITIONS_TO');
  }}
  const keys = new Set();
  keepEdges.forEach(e => {{ keys.add(e.source); keys.add(e.target); }});
  if (q) {{
    const ql = q.toLowerCase();
    RAW.nodes.filter(n => (n.title||'').toLowerCase().includes(ql) || n.key.includes(ql)).slice(0, 8).forEach(n => {{
      keys.add(n.key);
      RAW.edges.filter(e => e.source === n.key || e.target === n.key).slice(0, 10).forEach(e => {{ keepEdges.push(e); keys.add(e.source); keys.add(e.target); }});
    }});
  }}
  const list = [...keys].map(k => nodeMap.get(k)).filter(Boolean);
  const cx = W / 2, cy = H / 2, r = Math.min(W, H) * 0.38;
  if (view === 'grapple') {{
    const poses = list.filter(n => n.label === 'GrapplePose');
    const groups = new Map();
    for (const n of poses) {{
      const family = n.family || 'other';
      if (!groups.has(family)) groups.set(family, []);
      groups.get(family).push(n);
    }}
    const families = [...groups.keys()];
    nodes = [];
    families.forEach((family, fi) => {{
      const members = groups.get(family);
      const ang = (2 * Math.PI * fi) / families.length - Math.PI / 2;
      const gx = cx + Math.cos(ang) * r * 0.62;
      const gy = cy + Math.sin(ang) * r * 0.62;
      const spread = 36 + Math.sqrt(members.length) * 16;
      members.forEach((n, i) => {{
        const a = (2 * Math.PI * i) / Math.max(1, members.length);
        nodes.push({{ ...n, x: gx + Math.cos(a) * spread, y: gy + Math.sin(a) * spread, vx: 0, vy: 0 }});
      }});
    }});
    const placed = new Map(nodes.map(n => [n.key, n]));
    for (const n of list) {{
      if (n.label !== 'Position') continue;
      const hits = keepEdges.filter(e => e.rel === 'ALIGNS' && e.target === n.key).map(e => placed.get(e.source)).filter(Boolean);
      const x = hits.length ? hits.reduce((s, p) => s + p.x, 0) / hits.length : cx;
      const y = hits.length ? hits.reduce((s, p) => s + p.y, 0) / hits.length : cy;
      nodes.push({{ ...n, x, y, vx: 0, vy: 0 }});
    }}
  }} else {{
    nodes = list.map((n, i) => ({{
      ...n,
      x: cx + r * Math.cos((2 * Math.PI * i) / Math.max(1, list.length)),
      y: cy + r * Math.sin((2 * Math.PI * i) / Math.max(1, list.length)),
      vx: 0, vy: 0,
    }}));
  }}
  const byKey = new Map(nodes.map(n => [n.key, n]));
  edges = keepEdges.map(e => ({{ s: byKey.get(e.source), t: byKey.get(e.target), rel: e.rel, via: e.via }})).filter(e => e.s && e.t);
  document.getElementById('stats').textContent = `Showing ${{nodes.length}} nodes · ${{edges.length}} edges`;
  paintLegend();
}}

function paintLegend() {{
  const seen = new Set();
  const parts = [];
  for (const n of nodes) {{
    const kind = n.label === 'GrapplePose' ? 'GrapplePose' : (n.fundamental ? 'Fundamental' : n.label);
    if (!kind || seen.has(kind)) continue;
    seen.add(kind);
    const color = kind === 'Fundamental' ? COLORS.Fundamental : (COLORS[kind] || '#94a3b8');
    parts.push(`<span><span class="dot" style="background:${{color}}"></span>${{LEGEND_NODES[kind] || kind}}</span>`);
  }}
  const rels = new Set(edges.map(e => e.rel));
  for (const rel of Object.keys(LEGEND_EDGES)) {{
    if (!rels.has(rel)) continue;
    parts.push(`<span style="color:${{EDGE_COLORS[rel] || '#94a3b8'}}">&#9473; ${{LEGEND_EDGES[rel]}}</span>`);
  }}
  document.getElementById('legend').innerHTML = parts.join('');
}}

function step() {{
  if (nodes.length > 160) {{
    draw();
    if (dragging) requestAnimationFrame(step);
    return;
  }}
  const k = 120;
  for (let i = 0; i < nodes.length; i++) {{
    for (let j = i + 1; j < nodes.length; j++) {{
      const dx = nodes[j].x - nodes[i].x, dy = nodes[j].y - nodes[i].y;
      const d = Math.hypot(dx, dy) || 1;
      const f = (k * k) / (d * d) * 0.45;
      nodes[i].vx -= (dx / d) * f; nodes[i].vy -= (dy / d) * f;
      nodes[j].vx += (dx / d) * f; nodes[j].vy += (dy / d) * f;
    }}
  }}
  for (const e of edges) {{
    const dx = e.t.x - e.s.x, dy = e.t.y - e.s.y;
    const d = Math.hypot(dx, dy) || 1;
    const f = (d - 135) * 0.015;
    e.s.vx += (dx / d) * f; e.s.vy += (dy / d) * f;
    e.t.vx -= (dx / d) * f; e.t.vy -= (dy / d) * f;
  }}
  for (const n of nodes) {{
    if (n === dragging) continue;
    n.vx = (n.vx + (W / 2 - n.x) * 0.002) * 0.85;
    n.vy = (n.vy + (H / 2 - n.y) * 0.002) * 0.85;
    n.x = Math.max(40, Math.min(W - 40, n.x + n.vx));
    n.y = Math.max(40, Math.min(H - 40, n.y + n.vy));
  }}
  draw();
  requestAnimationFrame(step);
}}

function draw() {{
  ctx.clearRect(0, 0, W, H);
  ctx.font = '12px system-ui, sans-serif';
  const ordered = [...edges.filter(e => e.rel !== 'ALIGNS'), ...edges.filter(e => e.rel === 'ALIGNS')];
  for (const e of ordered) {{
    ctx.globalAlpha = e.rel === 'ALIGNS' ? 0.55 : 0.85;
    ctx.strokeStyle = EDGE_COLORS[e.rel] || '#475569';
    ctx.lineWidth = e.rel === 'BECOMES' ? 2.5 : (e.rel === 'ALIGNS' ? 1.6 : (e.rel === 'GRAPPLE' ? 1 : 1.3));
    ctx.beginPath(); ctx.moveTo(e.s.x, e.s.y); ctx.lineTo(e.t.x, e.t.y); ctx.stroke();
    ctx.globalAlpha = 1;
    if (e.rel === 'BECOMES' || e.rel === 'TRANSLATES_TO') {{
      ctx.fillStyle = EDGE_COLORS[e.rel];
      ctx.fillText(e.rel, (e.s.x + e.t.x) / 2 + 4, (e.s.y + e.t.y) / 2 - 4);
    }}
  }}
  const paint = [...nodes.filter(n => n.label !== 'Position'), ...nodes.filter(n => n.label === 'Position')];
  for (const n of paint) {{
    const fundamental = n.label === 'Position' && n.fundamental;
    const col = n.label === 'GrapplePose' ? COLORS.GrapplePose : (fundamental ? COLORS.Fundamental : (COLORS[n.label] || '#94a3b8'));
    const rad = n.label === 'GrapplePose' ? 3.5 : (fundamental ? 16 : (n.label === 'Position' ? 12 : (n === selected ? 10 : 7)));
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.arc(n.x, n.y, rad, 0, Math.PI * 2); ctx.fill();
    if (n.label === 'Position' || n === selected) {{
      ctx.strokeStyle = '#f8fafc';
      ctx.lineWidth = 2;
      ctx.stroke();
    }}
    if (n.label === 'Position' || nodes.length < 80 || n === selected) {{
      ctx.fillStyle = '#f8fafc';
      ctx.fillText(n.title || n.key, n.x + rad + 6, n.y + 4);
    }}
  }}
}}

function hit(x, y) {{
  return nodes.find(n => Math.hypot(n.x - x, n.y - y) < 16) || null;
}}

cv.addEventListener('mousedown', e => {{
  const r = cv.getBoundingClientRect();
  const n = hit(e.clientX - r.left, e.clientY - r.top);
  if (n) {{
    selected = dragging = n;
    const out = edges.filter(x => x.s === n).map(x => `&rarr; ${{x.via || '<em>' + x.rel + '</em>'}} ${{x.t.title}}`);
    const inc = edges.filter(x => x.t === n).map(x => `&larr; ${{x.via || '<em>' + x.rel + '</em>'}} ${{x.s.title}}`);
    document.getElementById('info').innerHTML =
      `<strong>${{n.title}}</strong> (${{n.label}}${{n.role ? ' · ' + n.role : ''}}${{n.fundamental ? ' · Fundamental' : ''}})<br/>` +
      (out.length ? `<br/><strong>Outgoing:</strong><br/>${{out.slice(0,8).join('<br/>')}}` : '') +
      (inc.length ? `<br/><strong>Incoming:</strong><br/>${{inc.slice(0,8).join('<br/>')}}` : '');
  }}
}});
cv.addEventListener('mousemove', e => {{
  if (!dragging) return;
  const r = cv.getBoundingClientRect();
  dragging.x = e.clientX - r.left; dragging.y = e.clientY - r.top;
  if (nodes.length > 160) draw();
}});
window.addEventListener('mouseup', () => dragging = null);

let activeView = 'grapple';
document.querySelectorAll('button[data-view]').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('button[data-view]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeView = btn.dataset.view;
    filterView(activeView, document.getElementById('search').value.trim());
  }});
}});
document.getElementById('search').addEventListener('input', e => filterView(activeView, e.target.value.trim()));
filterView('grapple');
step();
</script>
</body>
</html>
"""
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes; {len(nodes)} nodes, {len(edges)} edges)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
