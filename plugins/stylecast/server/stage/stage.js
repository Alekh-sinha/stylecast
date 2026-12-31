// Builds one scene from data and draws it at any moment: window.seek(t). Nothing runs on a clock,
// so a frame depends only on t and renders the same every time.
const S = window.SCENE;
const $ = (tag, cls, html, parent) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html;
  if (parent) parent.appendChild(e);
  return e;
};
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const rich = s => esc(s).replace(/\*([^*]+)\*/g, "<em>$1</em>");
const clamp = x => Math.max(0, Math.min(1, x));
const ease = x => 1 - Math.pow(1 - clamp(x), 3);
const spring = x => { x = clamp(x); return x >= 1 ? 1 : 1 - Math.exp(-6.5 * x) * Math.cos(8.5 * x); };
const smooth = x => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
const back = x => { x = clamp(x) - 1; return 1 + 2.4 * x * x * x + 1.4 * x * x; };
const moving = [];
const LEADIN = S.prev ? 0.35 : 0;
const anim = (el, at, fx = "up", dur = 0.9) => { moving.push({ el, at: Math.max(at, LEADIN), fx, dur }); return el; };
const ticks = [];
const when = i => (S.times[i] ?? 0.4 + i * 0.5);

const ICONS = {
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.300 8-3V5M4 12c0 1.700 3.600 3 8 3s8-1.300 8-3"/>',
  doc: '<path d="M6 2h9l5 5v15H6zM14 2v6h6M9 13h8M9 17h8"/>',
  brain: '<path d="M9 4a3 3 0 00-3 3 3 3 0 00-2 5 3 3 0 002 5 3 3 0 006 1V6a3 3 0 00-3-2zM15 4a3 3 0 013 3 3 3 0 012 5 3 3 0 01-2 5 3 3 0 01-6 1"/>',
  bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  shield: '<path d="M12 2l8 3v6c0 5-3.400 9-8 11-4.600-2-8-6-8-11V5zM8.500 12l2.500 2.500 4.500-5"/>',
  graph: '<circle cx="5" cy="6" r="2.500"/><circle cx="19" cy="7" r="2.500"/><circle cx="12" cy="18" r="2.500"/><path d="M7.500 6.200l9 .6M6.300 8.200l4.400 7.600M17.700 9.200l-4.400 6.600"/>',
  tree: '<path d="M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4"/>',
  warning: '<path d="M12 3l10 18H2zM12 10v4M12 17.500v.1"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
  money: '<circle cx="12" cy="12" r="9"/><path d="M15 9c-.5-1-1.600-1.500-3-1.500-1.700 0-3 .8-3 2.200 0 3 6 1.600 6 4.600 0 1.400-1.300 2.200-3 2.200-1.400 0-2.600-.6-3-1.600M12 5.500v13"/>',
  chat: '<path d="M4 4h16v12H10l-5 4v-4H4zM8 9h8M8 12h5"/>',
  code: '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6M14 4l-4 16"/>',
  filter: '<path d="M3 4h18l-7 8v6l-4 2v-8z"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17.500l9 5 9-5"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  gear: '<circle cx="12" cy="12" r="3.500"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M5 5l2.800 2.800M16.200 16.200L19 19M19 5l-2.800 2.800M7.800 16.200L5 19"/>',
  lock: '<path d="M5 11h14v10H5zM8 11V7a4 4 0 018 0v4M12 15v2"/>',
  split: '<path d="M12 3v6M12 9L5 16v5M12 9l7 7v5M9 6l3-3 3 3"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-5 4.500-7 8-7s7 2 8 7"/>',
};
const icon = (name, parent) => $("div", "icon", `<svg viewBox="0 0 24 24">${ICONS[name] || ICONS.doc}</svg>`, parent);
const HUES = ["#6d3df2", "#0a8fd8", "#13a04a", "#e07a00", "#d02f8c", "#7a6a00"];

document.body.className = S.theme;
const deco = $("div", "", "", document.body); deco.id = "deco";
[[-120, 470, 360], [1070, -150, 380], [1150, 560, 170]].forEach(([x, y, r], i) => {
  const b = $("div", "blob", "", deco);
  b.style.cssText = `left:${x}px;top:${y}px;width:${r}px;height:${r}px`;
  ticks.push(t => b.style.transform = `translate(${Math.sin(t * .5 + i * 2) * 18}px,${Math.cos(t * .4 + i) * 14}px)`);
});
[[1080, 30], [24, 560]].forEach(([x, y]) => $("div", "dots", "", deco).style.cssText = `left:${x}px;top:${y}px`);

const stage = $("div", "", "", document.body); stage.id = "stage";
const svg = (w, h, parent) => {
  const e = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  e.setAttribute("width", w); e.setAttribute("height", h); e.setAttribute("viewBox", `0 0 ${w} ${h}`);
  parent.appendChild(e); return e;
};
const shape = (parent, tag, attrs, text) => {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  parent.appendChild(e); return e;
};
const draw = (line, at, dur = 0.6) => {
  const len = line.getTotalLength();
  line.style.strokeDasharray = len;
  ticks.push(t => { line.style.strokeDashoffset = len * (1 - ease((t - at) / dur)); line.style.opacity = t < at ? 0 : 1; });
};
const notes = (list, parent, offset = 0) => (list || []).forEach((n, i) => {
  const d = $("div", "card note", `<b>${i + 1}</b><span>${rich(n)}</span>`, parent);
  anim(d, when(offset + i), "left");
});

let body;
if (S.visual !== "title" && S.visual !== "statement") {
  const head = $("div", "", "", stage); head.id = "head";
  if (S.kicker) anim($("div", "kicker", esc(S.kicker), head), 0, "left");
  anim($("h1", "", rich(S.headline), head), 0.1, "up");
  const area = $("div", "", "", stage); area.id = "body";
  body = $("div", "", "", area); body.id = "fit";
}
// With "notes", a visual gets a side column for them.
const split = () => {
  if (!(S.notes || []).length) return body;
  const side = $("div", "side", "", body), main = $("div", "main", "", side), aside = $("div", "aside", "", side);
  notes(S.notes, aside, S.noteOffset || 0);
  return main;
};

const builders = {
  title() {
    const c = $("div", "center", "", stage);
    if (S.number) anim($("div", "title-num", esc(S.number), c), 0.05, "pop");
    const h = $("h2", "", "", c);
    String(S.headline).split(" ").forEach((w, i) => {
      const s = $("span", "", rich(w) + "&nbsp;", h); s.style.display = "inline-block";
      anim(s, 0.2 + i * 0.09, "up");
    });
    if (S.subtitle) anim($("div", "sub", rich(S.subtitle), c), 0.7, "up");
  },
  statement() {
    const c = $("div", "center", "", stage);
    if (S.icon) anim(icon(S.icon, c), 0.05, "pop");
    if (S.kicker) anim($("div", "kicker", esc(S.kicker), c), 0.1, "fade");
    (S.lines || [S.headline]).forEach((l, i) => anim($("div", "big", rich(l), c), when(i), "up"));
  },
  cards() {
    const n = S.items.length, per = n <= 4 ? n : Math.ceil(n / 2);
    const r = $("div", "row wrap", "", body);
    S.items.forEach((it, i) => {
      const c = $("div", "card", "", r); c.style.width = `${Math.min(380, (1152 - 22 * (per - 1)) / per)}px`;
      if (it.icon) icon(it.icon, c);
      $("h3", "", rich(it.title), c); if (it.text) $("p", "", rich(it.text), c);
      anim(c, when(i), "pop"); c.dataset.float = i;
    });
  },
  flow() {
    const rows = S.rows || [{ steps: S.steps }];
    let n = 0;
    rows.forEach(row => {
      const box = $("div", "", "", body); box.style.margin = "10px 0";
      if (row.label) anim($("div", "rowlabel", esc(row.label), box), when(n), "fade");
      const r = $("div", "row", "", box);
      row.steps.forEach((it, i) => {
        const at = when(n++);
        if (i) {
          const a = $("div", "arrow", "", r), dot = $("i", "", "", a);
          anim(a, at - 0.15, "fade", 0.3);
          ticks.push(t => dot.style.left = `${((t * 0.9 + i * 0.3) % 1) * 30}px`);
        }
        const c = $("div", "card step", "", r);
        if (it.icon) icon(it.icon, c);
        $("h3", "", rich(it.title), c); if (it.text) $("p", "", rich(it.text), c);
        anim(c, at, "up");
      });
    });
  },
  compare() {
    const tones = { good: "#13a04a", bad: "#e0453a", neutral: "var(--accent)" };
    const r = $("div", "row", "", body);
    S.columns.forEach((col, i) => {
      const c = $("div", "card col", "", r);
      c.style.setProperty("--tone", tones[col.tone] || tones.neutral);
      $("h3", "", rich(col.title), c);
      const ul = $("ul", "", "", c);
      (col.points || []).forEach((p, j) => anim($("li", "", rich(p), ul), when(i) + 0.3 + j * 0.3, "left"));
      anim(c, when(i), "up");
    });
  },
  table() {
    const t = $("table", "", "", body);
    anim($("tr", "", S.headers.map(h => `<th>${rich(h)}</th>`).join(""), t), 0.3, "fade");
    S.rows.forEach((row, i) => anim($("tr", "", row.map(c => `<td>${rich(c)}</td>`).join(""), t), when(i), "fade"));
  },
  formula() {
    S.mathml.forEach((m, i) => {
      const row = $("div", "", "", body); row.style.textAlign = "center";
      anim($("div", "card formula", m, row), when(i), "pop").style.display = "inline-block";
    });
    notes(S.notes, body, S.mathml.length);
  },
  vectors() {
    const main = $("div", "side", "", body), left = $("div", "", "", main), right = $("div", "aside", "", main);
    right.style.width = "600px";
    const g = svg(470, 440, left), o = [60, 390], R = 330;
    shape(g, "path", { d: `M${o[0]} 20V${o[1]}H460`, stroke: "var(--soft)", "stroke-width": 2, fill: "none" });
    const longest = Math.max(...S.vectors.map(v => v.length));
    S.vectors.forEach((v, i) => {
      const a = v.angle * Math.PI / 180, r = R * v.length / longest, c = i ? HUES[i % HUES.length] : "#e8483a";
      const x = o[0] + Math.cos(a) * r, y = o[1] - Math.sin(a) * r, at = i ? when(i - 1) : 0.4;
      const line = shape(g, "path", { d: `M${o[0]} ${o[1]}L${x} ${y}`, stroke: c, "stroke-width": i ? 5 : 7, "stroke-linecap": "round" });
      draw(line, at);
      const dot = shape(g, "circle", { cx: x, cy: y, r: 8, fill: c });
      const name = shape(g, "text", { x: Math.min(x + 12, 330), y: y - 8, "font-size": 16, "font-weight": 600 }, v.label);
      [dot, name].forEach(e => ticks.push(t => e.style.opacity = clamp((t - at - 0.45) * 4)));
    });
    const t = $("table", "", "<tr><th>Against the query</th><th>Angle</th><th>Cosine</th><th>Dot</th><th>L2</th></tr>", right);
    anim(t.querySelector("tr"), 0.5, "fade");
    S.scores.forEach((s, i) => anim($("tr", "",
      `<td style="color:${HUES[(i + 1) % HUES.length]}">${esc(s.label)}</td><td>${s.angle}&deg;</td><td>${s.cosine}</td><td>${s.dot}</td><td>${s.l2}</td>`, t), when(i) + 0.4, "fade"));
    notes(S.notes, right, S.vectors.length - 1);
  },
  graph() {
    const host = split(), w = (S.notes || []).length ? 760 : 1100, h = 450, g = svg(w, h, host);
    g.style.display = "block"; g.style.margin = "0 auto";
    const at = Object.fromEntries(S.nodes.map((n, i) => [n.id, { x: 80 + n.x / 100 * (w - 160), y: 40 + n.y / 100 * (h - 80), i, n }]));
    const step = Math.max(0.12, Math.min(0.4, S.seconds * 0.45 / S.nodes.length));
    const born = id => 0.4 + at[id].i * step;
    const path = S.highlight || [];
    const lit = i => S.highlightAt + i * 0.7;
    S.edges.forEach(([a, b, label]) => {
      const A = at[a], B = at[b], t0 = Math.max(born(a), born(b));
      draw(shape(g, "path", { d: `M${A.x} ${A.y}L${B.x} ${B.y}`, stroke: "var(--soft)", "stroke-width": 2, fill: "none", "stroke-opacity": .5 }), t0);
      const k = path.findIndex((p, i) => i && ((path[i - 1] === a && p === b) || (path[i - 1] === b && p === a)));
      if (k > 0) draw(shape(g, "path", { d: `M${A.x} ${A.y}L${B.x} ${B.y}`, stroke: "var(--accent)", "stroke-width": 6, fill: "none" }), lit(k - 1));
      if (label) {
        const e = shape(g, "text", { x: (A.x + B.x) / 2, y: (A.y + B.y) / 2 - 6, "text-anchor": "middle", "font-size": 13, "font-weight": 500,
          style: "paint-order:stroke;stroke:#fff;stroke-width:5px;stroke-linejoin:round" }, label);
        ticks.push(t => e.style.opacity = clamp((t - t0 - 0.3) * 3));
      }
    });
    S.nodes.forEach(n => {
      const p = at[n.id], grp = shape(g, "g", {});
      const box = shape(grp, "rect", { rx: 20, height: 40, fill: "var(--card)", stroke: "var(--accent)", "stroke-width": 2.5 });
      const txt = shape(grp, "text", { x: p.x, y: p.y + 6, "text-anchor": "middle", "font-size": 16, "font-weight": 600 }, n.label);
      const bw = txt.getComputedTextLength() + 34;
      box.setAttribute("x", p.x - bw / 2); box.setAttribute("y", p.y - 20); box.setAttribute("width", bw);
      const k = path.indexOf(n.id);
      ticks.push(t => {
        const s = back((t - born(n.id)) / 0.5), on = k >= 0 && t >= lit(k);
        grp.setAttribute("transform", `translate(${p.x},${p.y}) scale(${Math.max(0.001, s)}) translate(${-p.x},${-p.y})`);
        grp.style.opacity = clamp((t - born(n.id)) * 5);
        box.setAttribute("fill", on ? "var(--accent)" : "var(--card)");
        txt.style.fill = on ? "#fff" : "var(--ink)";
      });
    });
  },
  tree() {
    const host = split(), w = (S.notes || []).length ? 760 : 1152;
    const g = svg(w, 450, host), leaves = [], nodes = [];
    const depthOf = (n, d) => Math.max(d, ...(n.children || []).map(c => depthOf(c, d + 1)));
    const depth = depthOf(S.root, 0);
    (function place(n, d, parent) {
      const me = { label: n.label, d, parent };
      nodes.push(me);
      if (n.children?.length) { const xs = n.children.map(c => place(c, d + 1, me).slot); me.slot = (xs[0] + xs.at(-1)) / 2; }
      else { me.slot = leaves.length; leaves.push(me); }
      return me;
    })(S.root, 0, null);
    const cell = w / leaves.length;
    nodes.forEach(n => { n.x = (n.slot + 0.5) * cell; n.y = 40 + n.d * (370 / Math.max(depth, 1)); });
    const path = S.path || [], lit = k => S.highlightAt + k * 0.9;
    nodes.forEach(n => {
      if (!n.parent) return;
      const d = `M${n.parent.x} ${n.parent.y + 26}C${n.parent.x} ${n.y - 50},${n.x} ${n.parent.y + 50},${n.x} ${n.y - 26}`;
      draw(shape(g, "path", { d, stroke: "var(--soft)", "stroke-width": 2, fill: "none", "stroke-opacity": .5 }), 0.3 + n.d * 0.5);
      const k = path.indexOf(n.label);
      if (k > 0) draw(shape(g, "path", { d, stroke: "var(--accent)", "stroke-width": 5, fill: "none" }), lit(k) - 0.5);
    });
    nodes.forEach(n => {
      const bw = Math.min(cell * (n.children ? 1 : 1) - 10, 230);
      const f = shape(g, "foreignObject", { x: n.x - bw / 2, y: n.y - 30, width: bw, height: 76 });
      const card = $("div", "card", esc(n.label), f);
      card.style.cssText = "padding:8px 10px;font-size:14px;font-weight:600;text-align:center;line-height:1.3;box-shadow:none;border:2.5px solid var(--accent)";
      const k = path.indexOf(n.label);
      ticks.push(t => {
        f.style.opacity = ease((t - 0.3 - n.d * 0.5) / 0.4);
        const on = k >= 0 && t >= lit(k);
        card.style.background = on ? "var(--accent)" : "var(--card)";
        card.style.color = on ? "#fff" : "var(--ink)";
      });
    });
  },
  hnsw() {
    const host = split(), w = (S.notes || []).length ? 760 : 1100, g = svg(w, 462, host), H = S.hnsw;
    g.style.display = "block"; g.style.margin = "0 auto";
    const top = H.layers.length - 1;
    const pos = (p, layer) => {
      const row = (top - layer) * (440 / H.layers.length) + 14, tall = 440 / H.layers.length - 30;
      return [120 + p[0] * (w - 200) + (1 - p[1]) * 40, row + p[1] * tall];
    };
    H.layers.forEach((ids, layer) => {
      const [, y] = pos([0, 0], layer), tall = 440 / H.layers.length - 30;
      const plane = shape(g, "path", { d: `M130 ${y - 9}H${w - 12}L${w - 62} ${y + tall + 9}H80Z`, fill: "var(--card)", "fill-opacity": .65, stroke: "var(--accent)", "stroke-opacity": .35 });
      const name = shape(g, "text", { x: 6, y: y + tall / 2, "font-size": 15, "font-weight": 600 }, `layer ${layer}`);
      const t0 = 0.3 + (top - layer) * 0.35;
      [plane, name].forEach(e => ticks.push(t => e.style.opacity = ease((t - t0) / 0.4)));
      H.edges[layer].forEach(([a, b]) => {
        const A = pos(H.points[a], layer), B = pos(H.points[b], layer);
        draw(shape(g, "path", { d: `M${A}L${B}`, stroke: "var(--soft)", "stroke-width": 1, "stroke-opacity": .45, fill: "none" }), t0 + 0.3);
      });
      ids.forEach(i => {
        const [x, py] = pos(H.points[i], layer);
        const c = shape(g, "circle", { cx: x, cy: py, r: 5, fill: "var(--accent)" });
        ticks.push(t => c.style.opacity = ease((t - t0 - 0.2) / 0.4));
      });
    });
    const each = Math.max(0.35, (S.seconds * 0.8 - S.highlightAt) / H.path.length);
    H.path.forEach((hop, k) => {
      if (!k) return;
      const prev = H.path[k - 1], A = pos(H.points[prev[1]], prev[0]), B = pos(H.points[hop[1]], hop[0]);
      draw(shape(g, "path", { d: `M${A}L${B}`, stroke: "#e8483a", "stroke-width": 4, fill: "none", "stroke-dasharray": prev[0] === hop[0] ? "" : "6 6" }), S.highlightAt + (k - 1) * each, each);
    });
    const q = pos(H.query, 0), star = shape(g, "text", { x: q[0], y: q[1] + 9, "text-anchor": "middle", "font-size": 30, style: "fill:#e8483a" }, "★");
    ticks.push(t => { star.style.opacity = clamp((t - 0.6) * 3); star.setAttribute("font-size", 30 + Math.sin(t * 5) * 4); });
    const tag = shape(g, "text", { x: w - 70, y: 458, "text-anchor": "end", "font-size": 14, "font-weight": 600 },
      `★ query   ·   compared ${H.compared} of ${H.points.length} vectors`);
    ticks.push(t => tag.style.opacity = clamp((t - S.highlightAt - (H.path.length - 1) * each) * 2));
  },
  chunks() {
    const host = split();
    const box = $("div", S.chunks.length > 4 && !(S.notes || []).length ? "cols" : "", "", host);
    const step = Math.max(0.25, Math.min(1.2, S.seconds * 0.6 / S.chunks.length));
    S.chunks.forEach((c, i) => {
      const d = $("div", "chunk", `<small>CHUNK ${i + 1} · ${c.text.length} characters</small>` +
        (c.overlap ? `<mark>${esc(c.text.slice(0, c.overlap))}</mark>` : "") + esc(c.text.slice(c.overlap)), box);
      d.style.setProperty("--hue", HUES[i % HUES.length]);
      anim(d, 0.6 + i * step, "left");
    });
  },
  code() {
    const host = split(), pre = $("pre", "", "", host);
    const paint = l => esc(l).replace(/(#.*$)|("[^"]*"|'[^']*')|\b(def|return|for|in|if|else|import|from|class|async|await|with|not|and|or|None|True|False)\b/g,
      (m, c, s, k) => c ? `<span class="c">${c}</span>` : s ? `<span class="s">${s}</span>` : `<span class="k">${k}</span>`);
    const lines = S.code.replace(/\s+$/, "").split("\n");
    lines.forEach((l, i) => {
      const d = $("div", "", paint(l), pre);
      anim(d, 0.3 + i * Math.min(0.12, 2 / lines.length), "fade", 0.3);
      const k = (S.highlight_lines || []).indexOf(i + 1);
      if (k >= 0) ticks.push(t => d.classList.toggle("hl", t >= S.highlightAt + k * 0.35));
    });
    anim(pre, 0.2, "up");
  },
  bars() {
    const max = Math.max(...S.items.map(i => i.value));
    S.items.forEach((it, i) => {
      const r = $("div", "bar", `<label>${rich(it.label)}</label><div class="track"><div class="fill"></div></div><span>${esc(it.display ?? it.value)}</span>`, body);
      const fill = r.querySelector(".fill");
      fill.style.width = `${Math.max(1, it.value / max * 100)}%`;
      anim(r, when(i), "fade");
      ticks.push(t => fill.style.transform = `scaleX(${ease((t - when(i)) / 0.9)})`);
    });
    notes(S.notes, body, S.items.length);
  },
  checklist() {
    S.rows.forEach((row, i) => {
      const r = $("div", "fixrow", "", body);
      anim($("div", "card p", rich(row.problem), r), when(i), "left");
      anim($("div", "card f", rich(row.fix), r), when(i) + 0.35, "up");
    });
  },
};
builders[S.visual]();

if (S.takeaway) {
  const t = $("div", "", `<span>${rich(S.takeaway)}</span>`, stage); t.id = "take";
  anim(t, S.takeawayAt, "up");
}
const cap = $("div", "", "<span></span>", document.body); cap.id = "cap";

// Shrink the content if it does not fit, and say by how much.
window.fit = () => {
  const f = document.getElementById("fit");
  if (!f) {
    const c = stage.querySelector(".center");
    return c.scrollHeight > c.clientHeight + 4 ? 0.5 : 1;
  }
  f.style.transform = "";
  const scale = Math.min(1, 462 / f.scrollHeight, 1152 / f.scrollWidth);
  if (scale < 1) f.style.transform = `scale(${scale})`;
  return scale;
};

// ---------- motion layer: camera, spotlight, parts that arrive one after another, transitions ----------
const world = $("div", "", "", document.body); world.id = "world"; world.className = S.theme;
world.append(deco, stage);
const prev = S.prev ? $("img", "", undefined, document.body) : null;
if (prev) { prev.id = "prev"; prev.src = S.prev; document.body.insertBefore(prev, world); }
const veil = $("div", "", "", document.body); veil.id = "veil";
document.body.appendChild(cap);

for (let i = 0; i < 26; i++) {
  const d = $("div", "mote", "", deco), x = (i * 397) % 1280, y = (i * 211) % 720, r = 3 + (i % 4) * 2, speed = 9 + (i % 5) * 6;
  d.style.cssText = `width:${r}px;height:${r}px;left:${x}px`;
  ticks.push(t => d.style.transform = `translate(${Math.sin(t * .7 + i) * 16}px,${((y - t * speed) % 760 + 760) % 760 - 20}px)`);
}

// Parts inside a card arrive in sequence, and icons draw themselves.
const parts = [];
moving.forEach(m => {
  [...m.el.querySelectorAll(":scope > .icon, :scope > h3, :scope > p")].forEach((el, k) =>
    parts.push({ el, at: m.at + 0.12 + k * 0.13, isIcon: el.classList.contains("icon") }));
});
document.querySelectorAll(".icon svg > *").forEach(p => p.setAttribute("pathLength", "1"));

// What the voice is on right now: the camera leans towards it and it lifts.
const focusable = moving.filter(m => m.el.matches(".card, .fixrow .p, tr, .bar, .chunk"))
  .filter(m => !m.el.closest("tr:first-child") || m.el.closest(".fixrow")).sort((a, b) => a.at - b.at);
let spots = [];
const locate = () => spots = focusable.map(m => {
  let x = m.el.offsetWidth / 2, y = m.el.offsetHeight / 2;
  for (let e = m.el; e && e !== stage; e = e.offsetParent) { x += e.offsetLeft; y += e.offsetTop; }
  return { m, at: m.at, x, y };
});

const camera = t => {
  let x = 0, y = 0, z = 0;
  if (spots.length > 1) {
    const last = spots.at(-1).at + 2.2;
    const keys = [...spots.map(s => ({ at: s.at, x: (640 - s.x) * 0.06, y: (360 - s.y) * 0.06, z: 0.045 })), { at: last, x: 0, y: 0, z: 0 }];
    for (const k of keys) {
      const p = smooth((t - k.at + 0.2) / 1.3);
      x += (k.x - x) * p; y += (k.y - y) * p; z += (k.z - z) * p;
    }
  }
  return { x: Math.max(-26, Math.min(26, x)), y: Math.max(-14, Math.min(14, y)), z };
};

const TRANSITION = 0.85;
const transition = t => {
  world.style.transform = ""; world.style.clipPath = ""; veil.style.opacity = 0;
  if (!prev) { world.style.opacity = clamp(t / 0.3); return; }
  const p = smooth(t / TRANSITION);
  world.style.opacity = 1;
  prev.style.display = p >= 1 ? "none" : "";
  prev.style.transform = ""; prev.style.opacity = 1; prev.style.filter = ""; prev.style.zIndex = "";
  if (S.transition === "cut") {
    prev.style.display = "none";
  } else if (S.transition === "dissolve") {
    const q = smooth(t / 0.6);
    prev.style.zIndex = 4; prev.style.opacity = 1 - q; prev.style.transform = `scale(${1 + 0.05 * q})`; prev.style.filter = `blur(${14 * q}px)`;
    prev.style.display = q >= 1 ? "none" : "";
  } else if (S.transition === "push") {
    prev.style.transform = `translateX(${-1280 * p}px) scale(${1 - 0.12 * Math.sin(Math.PI * p)})`;
    world.style.transform = `translateX(${1280 * (1 - p)}px) scale(${1 - 0.12 * Math.sin(Math.PI * p)})`;
  } else if (S.transition === "rise") {
    prev.style.transform = `translateY(${-240 * p}px) scale(${1 - 0.08 * p})`; prev.style.filter = `brightness(${1 - 0.25 * p})`;
    world.style.transform = `translateY(${720 * (1 - p)}px)`;
  } else if (S.transition === "zoom") {
    prev.style.transform = `scale(${1 + 1.3 * p})`; prev.style.filter = `blur(${10 * p}px)`;
    world.style.transform = `scale(${0.78 + 0.22 * p})`; world.style.opacity = clamp(p * 1.5 - 0.15);
  } else if (S.transition === "circle") {
    prev.style.transform = `scale(${1 + 0.08 * p})`;
    world.style.clipPath = `circle(${p * 800}px at 50% 50%)`;
  }
};

window.seek = t => {
  for (const { el, at, fx, dur } of moving) {
    const p = clamp((t - at) / dur), s = spring(p);
    let move = "";
    if (fx === "up") move = `translateY(${(1 - s) * 60}px) scale(${0.94 + 0.06 * s})`;
    if (fx === "left") move = `translateX(${(1 - s) * -90}px)`;
    if (fx === "pop") move = `perspective(900px) translateY(${(1 - s) * 50}px) rotateX(${(1 - ease(p)) * 38}deg) scale(${0.55 + 0.45 * s})`;
    el.style.opacity = clamp(p * 3);
    el.style.filter = p < 0.35 ? `blur(${(0.35 - p) * 16}px)` : "";
    el.style.transform = move;
  }
  // spotlight and idle float
  let live = -1;
  spots.forEach((s, i) => { if (t >= s.at) live = i; });
  const settled = spots.length > 1 && t > spots.at(-1).at + 2.2;
  spots.forEach((s, i) => {
    const on = smooth((t - s.at) / 0.6) * (settled ? 1 - smooth((t - spots.at(-1).at - 2.2) / 0.6) : i === live ? 1 : 1 - smooth((t - spots[i + 1]?.at) / 0.6));
    const el = s.m.el, p = clamp((t - s.at) / s.m.dur);
    if (p >= 0.999) el.style.transform = `translateY(${Math.sin(t * 1.5 + i * 1.4) * 4 - 9 * on}px) scale(${1 + 0.045 * on})`;
    if (el.classList.contains("card")) el.style.boxShadow = `0 ${14 + 14 * on}px ${36 + 24 * on}px rgba(60,30,160,${0.13 + 0.17 * on})`;
  });
  for (const { el, at, isIcon } of parts) {
    const p = clamp((t - at) / 0.8);
    el.style.opacity = clamp(p * 2.5);
    el.style.transform = isIcon ? `scale(${spring(p)}) rotate(${(1 - spring(p)) * -35}deg)` : `translateY(${(1 - ease(p)) * 18}px)`;
    if (isIcon) el.querySelectorAll("svg > *").forEach(n => { n.style.strokeDasharray = 1; n.style.strokeDashoffset = 1 - smooth((t - at - 0.1) / 1.1); });
  }
  ticks.forEach(f => f(t));

  const c = S.captions.find(c => t >= c.start && t < c.end);
  cap.firstChild.textContent = c ? c.text : "";
  cap.firstChild.style.display = c ? "" : "none";

  const cam = camera(t), arrive = spring(clamp((t - LEADIN * 0.5) / 1.4));
  const drift = t / S.seconds;
  // The headline stays put; only the picture under it is framed by the camera.
  const frame = document.getElementById("fit") ? document.getElementById("body") : stage;
  const body3d = document.getElementById("fit");
  if (body3d) {
    const sway = Math.sin(t * 0.55) * 1.1;
    frame.style.transform = `translate(${cam.x}px,${cam.y}px) scale(${1 + cam.z * 0.7 + 0.012 * drift}) perspective(1600px) rotateY(${(1 - arrive) * -14 + sway}deg) rotateX(${(1 - arrive) * 7 + Math.cos(t * 0.4) * 0.5}deg)`;
  }
  if (!body3d) stage.style.transform = `scale(${1 + 0.03 * drift})`;
  deco.style.transform = `translate(${-cam.x * 1.6 - drift * 30}px,${-cam.y * 1.6}px) scale(1.06)`;
  transition(t);
};
window.prepare = () => { const s = window.fit(); locate(); return s; };
