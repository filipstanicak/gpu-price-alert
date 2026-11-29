"""Static overview page with price-history charts.

  python dashboard.py --out site      -> site/index.html (self-contained; only the Geist web font is loaded from jsDelivr)

Built by the GitHub workflow after every polling run and published via GitHub Pages.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from config import AppConfig, load_config
from notify import pretty_shop
from storage import Storage

GROUPS = [("9070 XT", "Radeon RX 9070 XT"), ("5070 Ti", "GeForce RTX 5070 Ti"), ("5080", "GeForce RTX 5080")]


def group_of(name: str) -> str:
    return next((label for key, label in GROUPS if key.lower() in name.lower()), "Weitere")


def build_data(cfg: AppConfig, st: Storage, now: datetime) -> dict:
    cards = []
    for p in cfg.products:
        pts = st.db.execute(
            "SELECT fetched_at, total_eur, shop, offer_url FROM price_points WHERE product_id=? ORDER BY fetched_at",
            (p.id,)).fetchall()
        points = [[int(datetime.fromisoformat(r["fetched_at"]).timestamp() * 1000), round(r["total_eur"], 2),
                   pretty_shop(r["shop"])] for r in pts]
        stats = st.stats(p.id, now, cfg.rules_default.median_days)
        avail = st.get_state(f"avail:{p.id}")
        last = pts[-1] if pts else None
        cards.append({
            "id": p.id, "label": p.label, "name": p.name, "group": p.group or group_of(p.name),
            "target": p.target_price or None,
            "available": avail == "1",
            "current": round(last["total_eur"], 2) if last and avail == "1" else None,
            "shop": pretty_shop(last["shop"]) if last and avail == "1" else None,
            "url": (last["offer_url"] if last and avail == "1" and not last["offer_url"].startswith("https://geizhals.de/redir/")
                    else p.urls[0]),
            "min": stats.min_ever, "median": stats.median_7d,
            "points": points,
        })
    return {"generated": int(now.timestamp() * 1000), "cards": cards,
            "token_expires": cfg.trigger_token_expires.isoformat() if cfg.trigger_token_expires else None,
            "groups": list(dict.fromkeys(c["group"] for c in cards))}


def render(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", payload)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config")
    ap.add_argument("--db")
    ap.add_argument("--out", default="site")
    args = ap.parse_args()
    cfg = load_config(args.config)
    if args.db:
        cfg.database = args.db
    st = Storage(cfg.db_path)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    html = render(build_data(cfg, st, datetime.now(ZoneInfo(cfg.poll.timezone))))
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"wrote {out / 'index.html'} ({len(html) // 1024} KB)")


TEMPLATE = r"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Preisalarm</title>
<meta name="description" content="Bestpreise und Preisverlauf der beobachteten Produkte">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource-variable/geist@5.2.5/index.css">
<style>
/* Tokens: cool neutral greys + one accent (emerald) that only ever means "at or below target". */
:root {
  color-scheme: light;
  --page: #f3f3f4; --surface: #fcfcfc; --raised: #ffffff;
  --ink: #17171a; --ink-2: #4f4f57; --muted: #7c7c86;
  --line: #e3e3e6; --line-strong: #cfcfd4;
  --chart: #26262b; --chart-fill: rgba(38,38,43,0.07);
  --accent: #04704f; --accent-soft: rgba(4,112,79,0.09);
  --warn-bg: #fdf3e3; --warn-line: #e3b066; --warn-ink: #5c3a06;
  --shadow: 0 1px 2px rgba(23,23,26,0.04), 0 8px 24px -12px rgba(23,23,26,0.10);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #0b0b0d; --surface: #141417; --raised: #1b1b1f;
    --ink: #ececef; --ink-2: #a7a7b0; --muted: #7a7a84;
    --line: #232328; --line-strong: #34343b;
    --chart: #e4e4e8; --chart-fill: rgba(228,228,232,0.06);
    --accent: #3ecf9a; --accent-soft: rgba(62,207,154,0.10);
    --warn-bg: #2a1f0f; --warn-line: #8a6222; --warn-ink: #f3d9a9;
    --shadow: 0 1px 2px rgba(0,0,0,0.3), 0 8px 24px -12px rgba(0,0,0,0.5);
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #0b0b0d; --surface: #141417; --raised: #1b1b1f;
  --ink: #ececef; --ink-2: #a7a7b0; --muted: #7a7a84;
  --line: #232328; --line-strong: #34343b;
  --chart: #e4e4e8; --chart-fill: rgba(228,228,232,0.06);
  --accent: #3ecf9a; --accent-soft: rgba(62,207,154,0.10);
  --warn-bg: #2a1f0f; --warn-line: #8a6222; --warn-ink: #f3d9a9;
  --shadow: 0 1px 2px rgba(0,0,0,0.3), 0 8px 24px -12px rgba(0,0,0,0.5);
}
/* Radius scale: cards 14px, inner elements 8px, interactive controls full pill. */
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--page); color: var(--ink);
  font: 15px/1.5 "Geist Variable", system-ui, -apple-system, "Segoe UI", sans-serif;
  font-feature-settings: "ss01"; -webkit-font-smoothing: antialiased; }
.num { font-variant-numeric: tabular-nums; }
main { max-width: 1120px; margin: 0 auto; padding: 40px 16px 56px; }
a { color: inherit; }

/* header */
.top { display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; flex-wrap: wrap; }
.top h1 { font-size: 28px; line-height: 1.1; margin: 0; font-weight: 640; letter-spacing: -0.025em; }
.top p { margin: 6px 0 0; color: var(--ink-2); font-size: 14px; }
.top p b { color: var(--ink); font-weight: 560; }
.range { display: inline-flex; padding: 3px; gap: 2px; border-radius: 999px;
  background: var(--surface); border: 1px solid var(--line); }
.range button { font: inherit; font-size: 13px; font-weight: 500; padding: 6px 14px; border: 0; border-radius: 999px;
  background: transparent; color: var(--ink-2); cursor: pointer; transition: background .15s, color .15s; }
.range button:hover { color: var(--ink); }
.range button[aria-pressed="true"] { background: var(--ink); color: var(--page); }
.range button:active { transform: translateY(1px); }
button:focus-visible, a:focus-visible, svg:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }

.alert { margin: 24px 0 0; padding: 14px 16px; border-radius: 14px; font-size: 14px; line-height: 1.5;
  background: var(--warn-bg); color: var(--warn-ink); border: 1px solid var(--warn-line); }
.alert strong { font-weight: 640; }

/* summary */
.summary { margin-top: 28px; background: var(--surface); border: 1px solid var(--line); border-radius: 14px;
  box-shadow: var(--shadow); overflow: hidden; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th { text-align: left; font-weight: 500; font-size: 12.5px; color: var(--muted); padding: 12px 18px 10px; }
td { padding: 12px 18px; border-top: 1px solid var(--line); vertical-align: baseline; }
th.r, td.r { text-align: right; white-space: nowrap; }
td.name a { text-decoration: none; font-weight: 540; }
td.name a:hover { text-decoration: underline; text-underline-offset: 3px; text-decoration-color: var(--line-strong); }
td.name small { display: block; color: var(--muted); font-size: 12.5px; margin-top: 1px; }
tr.grp td { border-top: 1px solid var(--line); padding: 16px 18px 6px; font-size: 12.5px; color: var(--muted); font-weight: 500; }
tbody tr.grp:first-child td { border-top: 0; }
.hit { color: var(--accent); font-weight: 600; }
.none { color: var(--muted); }

/* cards */
h2 { font-size: 17px; font-weight: 620; letter-spacing: -0.01em; margin: 44px 0 14px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 14px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; box-shadow: var(--shadow);
  padding: 18px 18px 10px; position: relative; transition: border-color .2s; }
.card:hover { border-color: var(--line-strong); }
.card.is-hit { border-color: color-mix(in srgb, var(--accent) 45%, var(--line)); }
.card-head { display: grid; grid-template-columns: 1fr auto; gap: 4px 16px; align-items: start; }
.card h3 { font-size: 15px; font-weight: 600; margin: 0; letter-spacing: -0.005em; }
.card h3 a { text-decoration: none; }
.card h3 a:hover { text-decoration: underline; text-underline-offset: 3px; text-decoration-color: var(--line-strong); }
.card .shop { color: var(--muted); font-size: 13px; margin: 2px 0 0; }
.card .now { font-size: 24px; font-weight: 600; letter-spacing: -0.02em; text-align: right; line-height: 1.15; }
.card .delta { font-size: 12.5px; color: var(--ink-2); text-align: right; margin-top: 3px; }
.card .delta.hit { display: inline-block; padding: 2px 8px; border-radius: 999px; background: var(--accent-soft); }
.plot { position: relative; height: 176px; margin-top: 14px; }
.plot svg { display: block; width: 100%; height: 100%; overflow: visible; }
.empty { height: 176px; margin: 14px 0 8px; display: grid; place-items: center; text-align: center; padding: 0 24px;
  color: var(--muted); font-size: 13px; border-radius: 8px; background: var(--page); }
.tick { fill: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; }
.tip { position: absolute; pointer-events: none; background: var(--raised); border: 1px solid var(--line-strong);
  border-radius: 8px; padding: 7px 10px; font-size: 12px; box-shadow: var(--shadow); white-space: nowrap;
  display: none; z-index: 1; }
.tip strong { display: block; font-size: 14px; font-weight: 600; }
.tip span { color: var(--ink-2); }

footer { margin-top: 48px; padding-top: 18px; border-top: 1px solid var(--line); color: var(--muted); font-size: 12.5px;
  max-width: 70ch; line-height: 1.6; }

@media (max-width: 640px) {
  main { padding-top: 28px; }
  .top h1 { font-size: 24px; }
  .hide-sm { display: none; }
  th, td { padding-left: 14px; padding-right: 14px; }
  .grid { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: no-preference) {
  .card { animation: rise .45s cubic-bezier(.16,1,.3,1) both; animation-delay: calc(var(--i, 0) * 40ms); }
  @keyframes rise { from { opacity: 0; transform: translateY(6px); } }
}
</style>
</head>
<body>
<main>
  <header class="top">
    <div>
      <h1>Preisalarm</h1>
      <p id="meta"></p>
    </div>
    <div class="range" role="group" aria-label="Zeitraum der Diagramme">
      <button type="button" data-range="86400000">24 Std.</button>
      <button type="button" data-range="604800000">7 Tage</button>
      <button type="button" data-range="0" aria-pressed="true">Alles</button>
    </div>
  </header>
  <div id="alert" class="alert" role="alert" hidden></div>

  <section class="summary" aria-label="Übersicht">
    <table>
      <thead><tr><th>Produkt</th><th class="r">Bestpreis</th><th class="r">Zum Ziel</th>
        <th class="r hide-sm">Tiefstpreis</th></tr></thead>
      <tbody id="rows"></tbody>
    </table>
  </section>

  <div id="charts"></div>

  <footer>
    Günstigstes Angebot der erlaubten Shops, nur Produktpreis ohne Versand. Der Lieferstatus wird nicht
    berücksichtigt, er steht in der Push-Nachricht. Quellen: Geizhals.de und Alternate, aktualisiert bei jedem Abruf.
  </footer>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
(() => {
  const DATA = JSON.parse(document.getElementById("data").textContent);
  const TZ = "Europe/Berlin";
  const fmtEur = v => v == null ? "-" : new Intl.NumberFormat("de-DE", {
    style: "currency", currency: "EUR", maximumFractionDigits: Number.isInteger(v) ? 0 : 2,
    minimumFractionDigits: Number.isInteger(v) ? 0 : 2 }).format(v);
  const fmtWhole = v => fmtEur(Math.round(v));
  const fDateTime = new Intl.DateTimeFormat("de-DE", { timeZone: TZ, weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const fTime = new Intl.DateTimeFormat("de-DE", { timeZone: TZ, hour: "2-digit", minute: "2-digit" });
  const fDay = new Intl.DateTimeFormat("de-DE", { timeZone: TZ, day: "2-digit", month: "2-digit" });
  const el = (tag, attrs = {}, text) => { const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text != null) e.textContent = text; return e; };
  const NS = "http://www.w3.org/2000/svg";
  const svgEl = (tag, attrs = {}) => { const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
  const isHit = c => c.current != null && c.target && c.current <= c.target;
  const deltaText = c => {
    if (c.current == null || !c.target) return "";
    const d = c.current - c.target;
    return d <= 0 ? "Ziel erreicht" : fmtWhole(d) + " über Ziel";
  };

  const hits = DATA.cards.filter(isHit).length;
  const meta = document.getElementById("meta");
  meta.append(DATA.cards.length + " Produkte, ", el("b", {}, hits ? hits + " am Ziel" : "keins am Ziel"),
              ". Stand " + fDateTime.format(DATA.generated));

  // token expiry warning, checked against the viewer's clock so it also shows once the page stopped updating
  if (DATA.token_expires) {
    const exp = new Date(DATA.token_expires + "T23:59:59+01:00");
    const days = Math.ceil((exp - Date.now()) / 86400000);
    if (days <= 7) {
      const box = document.getElementById("alert");
      const when = new Intl.DateTimeFormat("de-DE", { timeZone: TZ, day: "2-digit", month: "2-digit", year: "numeric" }).format(exp);
      box.append(el("strong", {}, days < 0 ? "GitHub-Token abgelaufen (" + when + ")."
        : "GitHub-Token läuft " + (days === 0 ? "heute" : days === 1 ? "morgen" : "in " + days + " Tagen") + " ab (" + when + ")."));
      box.append(" " + (days < 0 ? "Der Preisalarm läuft nicht mehr." : "Danach stoppt der Preisalarm.")
        + " Token auf GitHub neu erzeugen, bei cron-job.org eintragen und das neue Datum in config.yaml (trigger_token_expires) setzen.");
      box.hidden = false;
    }
  }

  // ---------- summary table, grouped ----------
  const rows = document.getElementById("rows");
  for (const g of DATA.groups) {
    const cards = DATA.cards.filter(c => c.group === g);
    if (!cards.length) continue;
    if (DATA.groups.length > 1) { const tr = el("tr", { class: "grp" }); tr.append(el("td", { colspan: "4" }, g)); rows.append(tr); }
    for (const c of cards) {
      const tr = el("tr");
      const name = el("td", { class: "name" });
      name.append(el("a", { href: c.url, target: "_blank", rel: "noopener" }, c.label));
      if (c.shop) name.append(el("small", {}, c.shop));
      const price = el("td", { class: "r num" + (c.current == null ? " none" : "") }, c.current != null ? fmtEur(c.current) : "kein Angebot");
      const dt = deltaText(c);
      const delta = el("td", { class: "r" + (isHit(c) ? " hit" : dt ? " num" : " none") }, dt ? (isHit(c) ? "erreicht" : "+" + fmtWhole(c.current - c.target)) : "-");
      tr.append(name, price, delta, el("td", { class: "r num hide-sm" }, fmtEur(c.min)));
      rows.append(tr);
    }
  }

  // ---------- cards with charts ----------
  const charts = document.getElementById("charts");
  const plots = [];
  let i = 0;
  for (const g of DATA.groups) {
    const cards = DATA.cards.filter(c => c.group === g);
    if (!cards.length) continue;
    charts.append(el("h2", {}, g));
    const grid = el("div", { class: "grid" }); charts.append(grid);
    for (const c of cards) {
      const card = el("article", { class: "card" + (isHit(c) ? " is-hit" : ""), style: "--i:" + i++ });
      const head = el("div", { class: "card-head" });
      const left = el("div"); const h3 = el("h3"); h3.append(el("a", { href: c.url, target: "_blank", rel: "noopener" }, c.label));
      left.append(h3, el("p", { class: "shop" }, c.current != null ? c.shop : "Gerade kein Angebot"));
      const right = el("div");
      right.append(el("div", { class: "now num" }, c.current != null ? fmtEur(c.current) : "-"));
      const dt = deltaText(c);
      if (dt) right.append(el("div", { class: "delta" + (isHit(c) ? " hit" : "") }, dt));
      else if (c.target) right.append(el("div", { class: "delta" }, "Ziel " + fmtEur(c.target)));
      head.append(left, right);
      const plot = el("div", { class: "plot" });
      card.append(head, plot); grid.append(card);
      plots.push({ c, plot });
    }
  }

  let range = 0;
  const niceStep = span => { const raw = span / 4, p = 10 ** Math.floor(Math.log10(raw)), n = raw / p;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p; };

  function draw({ c, plot }) {
    plot.replaceChildren();
    const end = DATA.generated;
    const pts = c.points.filter(p => !range || p[0] >= end - range);
    if (!pts.length) {
      plot.className = "empty";
      plot.textContent = c.points.length ? "Keine Preise in diesem Zeitraum" : "Noch kein Preisverlauf. Er beginnt mit dem ersten passenden Angebot.";
      return;
    }
    plot.className = "plot";
    const W = plot.clientWidth || 320, H = 176, L = 50, R = 6, T = 8, B = 22;
    let t0 = pts[0][0], t1 = Math.max(end, pts[pts.length - 1][0]);
    if (t1 - t0 < 3600e3) t0 = t1 - 3600e3;
    const vals = pts.map(p => p[1]).concat(c.target ? [c.target] : []);
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = Math.max(10, (hi - lo) * 0.08); lo -= pad; hi += pad;
    const step = niceStep(hi - lo); lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
    const x = t => L + (t - t0) / (t1 - t0) * (W - L - R);
    const y = v => T + (hi - v) / (hi - lo) * (H - T - B);
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: "0",
      "aria-label": `Preisverlauf ${c.label}: zuletzt ${fmtEur(pts[pts.length - 1][1])}. Pfeiltasten zeigen einzelne Preise.` });
    for (let v = lo; v <= hi + 1e-6; v += step) {
      svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "var(--line)", "stroke-width": 1 }));
      const t = svgEl("text", { x: L - 8, y: y(v) + 3.5, "text-anchor": "end", class: "tick" });
      t.textContent = fmtEur(v); svg.append(t);
    }
    const span = t1 - t0, n = Math.max(2, Math.min(5, Math.floor((W - L - R) / 80)));
    for (let k = 0; k <= n; k++) {
      const tt = t0 + span * k / n;
      const t = svgEl("text", { x: x(tt), y: H - 4, "text-anchor": k === 0 ? "start" : k === n ? "end" : "middle", class: "tick" });
      t.textContent = span <= 36 * 3600e3 ? fTime.format(tt) : fDay.format(tt); svg.append(t);
    }
    // step line: a price holds until the next observation, the last one until now
    let d = `M${x(pts[0][0])},${y(pts[0][1])}`;
    for (let k = 1; k < pts.length; k++) d += `H${x(pts[k][0])}V${y(pts[k][1])}`;
    d += `H${x(t1)}`;
    svg.append(svgEl("path", { d: d + `V${H - B}H${x(pts[0][0])}Z`, fill: "var(--chart-fill)", stroke: "none" }));
    let targetLabel = null;
    if (c.target) {
      const hit = isHit(c);
      svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(c.target), y2: y(c.target),
        stroke: hit ? "var(--accent)" : "var(--muted)", "stroke-width": 1.25, "stroke-dasharray": "4 4" }));
      targetLabel = svgEl("text", { x: W - R, y: y(c.target) - 6, "text-anchor": "end", class: "tick",
        stroke: "var(--surface)", "stroke-width": 4, "paint-order": "stroke", "stroke-linejoin": "round" });
      if (hit) targetLabel.setAttribute("style", "fill: var(--accent)");
      targetLabel.textContent = "Ziel " + fmtEur(c.target);
    }
    svg.append(svgEl("path", { d, fill: "none", stroke: "var(--chart)", "stroke-width": 1.75, "stroke-linejoin": "round" }));
    const lp = pts[pts.length - 1];
    svg.append(svgEl("circle", { cx: x(lp[0]), cy: y(lp[1]), r: 3.5, fill: "var(--chart)", stroke: "var(--surface)", "stroke-width": 2 }));
    if (targetLabel) svg.append(targetLabel);
    const cross = svgEl("line", { y1: T, y2: H - B, stroke: "var(--line-strong)", "stroke-width": 1, visibility: "hidden" });
    const dot = svgEl("circle", { r: 4.5, fill: "var(--chart)", stroke: "var(--surface)", "stroke-width": 2, visibility: "hidden" });
    svg.append(cross, dot);
    const tip = el("div", { class: "tip", role: "status" });
    plot.append(svg, tip);
    let idx = pts.length - 1;
    const show = k => {
      idx = Math.max(0, Math.min(pts.length - 1, k)); const p = pts[idx];
      cross.setAttribute("x1", x(p[0])); cross.setAttribute("x2", x(p[0])); cross.setAttribute("visibility", "visible");
      dot.setAttribute("cx", x(p[0])); dot.setAttribute("cy", y(p[1])); dot.setAttribute("visibility", "visible");
      tip.replaceChildren(el("strong", { class: "num" }, fmtEur(p[1])), el("span", {}, p[2] + ", " + fDateTime.format(p[0])));
      tip.style.display = "block";
      const tx = x(p[0]), tw = tip.offsetWidth;
      tip.style.left = Math.max(0, Math.min(W - tw, tx - tw / 2)) + "px";
      tip.style.top = Math.max(-8, y(p[1]) - tip.offsetHeight - 12) + "px";
    };
    const hide = () => { tip.style.display = "none"; cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
    svg.addEventListener("pointermove", e => {
      const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width;
      let best = 0, bd = Infinity;
      pts.forEach((p, k) => { const dd = Math.abs(x(p[0]) - px); if (dd < bd) { bd = dd; best = k; } });
      show(best);
    });
    svg.addEventListener("pointerleave", hide);
    svg.addEventListener("focus", () => show(idx));
    svg.addEventListener("blur", hide);
    svg.addEventListener("keydown", e => {
      if (e.key === "ArrowLeft") { show(idx - 1); e.preventDefault(); }
      if (e.key === "ArrowRight") { show(idx + 1); e.preventDefault(); }
    });
  }

  const drawAll = () => plots.forEach(draw);
  document.querySelectorAll(".range button").forEach(b => b.addEventListener("click", () => {
    range = Number(b.dataset.range);
    document.querySelectorAll(".range button").forEach(o => o.setAttribute("aria-pressed", String(o === b)));
    drawAll();
  }));
  let rt; new ResizeObserver(() => { clearTimeout(rt); rt = setTimeout(drawAll, 80); }).observe(charts);
  drawAll();
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
