"""Static overview page with price-history charts.

  python dashboard.py --out site      -> site/index.html (self-contained; only the Fira web fonts are loaded from jsDelivr)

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
<meta name="theme-color" content="#0f172a" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f1f5f9" media="(prefers-color-scheme: light)">
<script>
/* Colour schemes, applied before first paint (no flash). The choice is a per-device convenience in localStorage.
   Per scheme: series = price line, good = "target reached" only, warn = warnings only (red where the series is warm). */
window.THEMES = (() => {
  const mk = (name, mode, c) => ({ name, mode, c });
  const t = (page, surface, raised, ink, ink2, muted, line, lineS, series, good, warn) => ({
    page, surface, raised, ink, "ink-2": ink2, muted, line, "line-strong": lineS, series, good, warn });
  return {
    auto: { name: "Automatisch", mode: "auto" },
    slate: mk("Schiefer und Blau", "dark", t("#0f172a", "#172033", "#1e293b", "#f8fafc", "#cbd5e1", "#94a3b8", "rgba(148,163,184,0.14)", "rgba(148,163,184,0.30)", "#60a5fa", "#22c55e", "#f59e0b")),
    indigo: mk("Mitternacht und Indigo", "dark", t("#020617", "#0e1223", "#161b30", "#f1f5f9", "#c7ccd8", "#8b93a7", "rgba(139,147,167,0.15)", "rgba(139,147,167,0.32)", "#818cf8", "#34d399", "#f59e0b")),
    amber: mk("Graphit und Bernstein", "dark", t("#121212", "#1c1c1c", "#252525", "#f5f5f4", "#d4d4d8", "#a1a1aa", "rgba(161,161,170,0.15)", "rgba(161,161,170,0.32)", "#fbbf24", "#4ade80", "#f87171")),
    deepsea: mk("Tiefsee und Limette", "dark", t("#0b1a24", "#10242f", "#16303d", "#ecfeff", "#c3dde4", "#8fb3bf", "rgba(143,179,191,0.15)", "rgba(143,179,191,0.32)", "#38bdf8", "#a3e635", "#f59e0b")),
    coral: mk("Kohle und Koralle", "dark", t("#141416", "#1d1d21", "#26262b", "#f4f4f5", "#d4d4d8", "#9f9fa8", "rgba(159,159,168,0.15)", "rgba(159,159,168,0.32)", "#fb7185", "#34d399", "#f59e0b")),
    contrast: mk("Hoher Kontrast", "dark", t("#050505", "#0e0e0e", "#181818", "#fafafa", "#e5e5e5", "#c4c4c4", "rgba(255,255,255,0.28)", "rgba(255,255,255,0.55)", "#ffd60a", "#00e676", "#ff6b6b")),
    ice: mk("Hell: Eis und Kobalt", "light", t("#eef2f7", "#fbfcfe", "#ffffff", "#0f172a", "#334155", "#64748b", "#e2e8f0", "#cbd5e1", "#1d4ed8", "#047857", "#b45309")),
    mist: mk("Hell: Nebel und Rost", "light", t("#f2f4f5", "#fcfdfd", "#ffffff", "#14211f", "#3b4a4a", "#5f6f70", "#dfe5e6", "#c6d0d1", "#c2410c", "#15803d", "#b91c1c")),
  };
})();
window.applyTheme = key => {
  const th = THEMES[key] || THEMES.auto, r = document.documentElement;
  const props = ["page", "surface", "raised", "ink", "ink-2", "muted", "line", "line-strong", "series", "good", "warn"];
  const derived = ["bar", "series-fill", "good-soft", "warn-bg", "warn-line", "warn-ink", "ring"];
  if (th.mode === "auto") {
    for (const k of [...props, ...derived]) r.style.removeProperty("--" + k);
    r.removeAttribute("data-theme"); r.style.colorScheme = "";
  } else {
    const c = th.c, light = th.mode === "light";
    for (const k of props) r.style.setProperty("--" + k, c[k]);
    const mix = (col, pct) => "color-mix(in srgb, " + col + " " + pct + "%, transparent)";
    r.style.setProperty("--bar", mix(c.page, light ? 80 : 74));
    r.style.setProperty("--series-fill", mix(c.series, light ? 9 : 13));
    r.style.setProperty("--good-soft", mix(c.good, light ? 11 : 15));
    r.style.setProperty("--warn-bg", mix(c.warn, light ? 9 : 11));
    r.style.setProperty("--warn-line", mix(c.warn, 45));
    r.style.setProperty("--warn-ink", "color-mix(in srgb, " + c.warn + " " + (light ? 70 : 55) + "%, " + c.ink + ")");
    r.style.setProperty("--ring", c.ink);
    r.setAttribute("data-theme", th.mode); r.style.colorScheme = th.mode;
  }
  const bg = th.mode === "auto" ? null : th.c.page;
  document.querySelectorAll('meta[name="theme-color"]').forEach(m => {
    if (!m.dataset.orig) m.dataset.orig = m.getAttribute("content");
    m.setAttribute("content", bg || m.dataset.orig);
  });
};
(() => { let k = "auto"; try { k = localStorage.getItem("preisalarm-theme") || "auto"; } catch (e) {} applyTheme(k); })();
</script>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/fira-sans@5.2.5/400.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/fira-sans@5.2.5/500.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/fira-sans@5.2.5/600.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource-variable/fira-code@5.2.5/index.css">
<style>
/* Design system (ui-ux-pro-max, "price monitoring dashboard"): slate neutrals, blue for the price series,
   green only for "target reached", amber only for warnings. Fira Sans for text, Fira Code for numbers. */
:root {
  color-scheme: light;
  --page: #f1f5f9; --surface: #fcfdfe; --raised: #ffffff; --bar: rgba(241,245,249,0.78);
  --ink: #0f172a; --ink-2: #334155; --muted: #64748b;
  --line: #e2e8f0; --line-strong: #cbd5e1;
  --series: #2563eb; --series-fill: rgba(37,99,235,0.10);
  --good: #15803d; --good-soft: rgba(21,128,61,0.10);
  --warn: #b45309; --warn-bg: #fef6e7; --warn-line: #f2c879; --warn-ink: #78350f;
  --ring: #0f172a;
  --shadow: 0 1px 2px rgba(15,23,42,0.05), 0 10px 30px -16px rgba(15,23,42,0.18);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #0f172a; --surface: #172033; --raised: #1e293b; --bar: rgba(15,23,42,0.72);
    --ink: #f8fafc; --ink-2: #cbd5e1; --muted: #94a3b8;
    --line: rgba(148,163,184,0.14); --line-strong: rgba(148,163,184,0.30);
    --series: #60a5fa; --series-fill: rgba(96,165,250,0.12);
    --good: #22c55e; --good-soft: rgba(34,197,94,0.13);
    --warn: #f59e0b; --warn-bg: rgba(245,158,11,0.10); --warn-line: rgba(245,158,11,0.40); --warn-ink: #fcd9a0;
    --ring: #f8fafc;
    --shadow: 0 1px 2px rgba(0,0,0,0.25), 0 10px 30px -16px rgba(0,0,0,0.6);
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #0f172a; --surface: #172033; --raised: #1e293b; --bar: rgba(15,23,42,0.72);
  --ink: #f8fafc; --ink-2: #cbd5e1; --muted: #94a3b8;
  --line: rgba(148,163,184,0.14); --line-strong: rgba(148,163,184,0.30);
  --series: #60a5fa; --series-fill: rgba(96,165,250,0.12);
  --good: #22c55e; --good-soft: rgba(34,197,94,0.13);
  --warn: #f59e0b; --warn-bg: rgba(245,158,11,0.10); --warn-line: rgba(245,158,11,0.40); --warn-ink: #fcd9a0;
  --ring: #f8fafc;
  --shadow: 0 1px 2px rgba(0,0,0,0.25), 0 10px 30px -16px rgba(0,0,0,0.6);
}
/* Radius scale: panels 16px, inner elements 10px, controls full pill. */
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--page); color: var(--ink);
  font: 16px/1.5 "Fira Sans", system-ui, -apple-system, "Segoe UI", sans-serif; -webkit-font-smoothing: antialiased; }
.num { font-family: "Fira Code Variable", ui-monospace, "SF Mono", Menlo, monospace; font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em; }
a { color: inherit; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 0 16px; }
button:focus-visible, a:focus-visible, svg:focus-visible { outline: 2px solid var(--ring); outline-offset: 2px; border-radius: 6px; }

/* sticky bar (frosted, solid fallback) */
.bar { position: sticky; top: 0; z-index: 10; background: var(--bar); border-bottom: 1px solid var(--line);
  -webkit-backdrop-filter: blur(14px) saturate(160%); backdrop-filter: blur(14px) saturate(160%); }
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) { .bar { background: var(--page); } }
@media (prefers-reduced-transparency: reduce) { .bar { background: var(--page); backdrop-filter: none; -webkit-backdrop-filter: none; } }
.bar .wrap { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 60px; }
.brand { font-weight: 600; font-size: 17px; letter-spacing: -0.01em; }
.range { display: inline-flex; padding: 3px; gap: 2px; border-radius: 999px; background: var(--surface); border: 1px solid var(--line); }
.range button { font: inherit; font-size: 14px; font-weight: 500; min-height: 36px; padding: 0 14px; border: 0; border-radius: 999px;
  background: transparent; color: var(--ink-2); cursor: pointer; transition: background-color .18s ease, color .18s ease; }
.range button:hover { color: var(--ink); }
.range button[aria-pressed="true"] { background: var(--ink); color: var(--page); }

/* .wrap resets padding, so main needs the more specific selector to keep its vertical space */
main.wrap { padding-top: 24px; padding-bottom: 8px; }

/* status tiles */
.stats { display: grid; grid-template-columns: 1fr 1.6fr 1fr; gap: 12px; }
.tile { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 16px 18px; box-shadow: var(--shadow); min-width: 0; }
.tile .k { font-size: 13px; color: var(--muted); }
.tile .v { font-size: 26px; font-weight: 600; line-height: 1.2; margin-top: 4px; letter-spacing: -0.02em; }
.tile .v small { font-size: 15px; font-weight: 500; color: var(--muted); letter-spacing: 0; }
.tile .s { font-size: 14px; color: var(--ink-2); margin-top: 2px; overflow-wrap: anywhere; }
.tile.good { border-color: color-mix(in srgb, var(--good) 45%, var(--line)); }
.tile.good .v { color: var(--good); }
.tile.stale { border-color: var(--warn-line); background: var(--warn-bg); }
.tile.stale .v { color: var(--warn); }

.alert { margin: 0 0 16px; padding: 14px 16px; border-radius: 16px; font-size: 15px;
  background: var(--warn-bg); color: var(--warn-ink); border: 1px solid var(--warn-line); }
.alert strong { font-weight: 600; }

/* summary table (also the accessible fallback for the charts) */
.panel { margin-top: 16px; background: var(--surface); border: 1px solid var(--line); border-radius: 16px; box-shadow: var(--shadow); overflow: hidden; }
table { width: 100%; border-collapse: collapse; font-size: 15px; }
.summary { display: grid; gap: 12px; margin-top: 16px; }
.summary .panel { margin-top: 0; }
caption { text-align: left; padding: 14px 18px 2px; font-weight: 600; font-size: 16px; }
caption span { font-weight: 400; color: var(--muted); font-size: 14px; margin-left: 6px; }
col.c-name { width: auto; } col.c-num { width: 22%; }
th { text-align: left; font-weight: 500; font-size: 13px; color: var(--muted); padding: 10px 18px; }
td { padding: 12px 18px; border-top: 1px solid var(--line); vertical-align: baseline; }
th.r, td.r { text-align: right; white-space: nowrap; }
td.name a { text-decoration: none; font-weight: 500; }
td.name a:hover { text-decoration: underline; text-underline-offset: 3px; text-decoration-color: var(--line-strong); }
td.name small { display: block; color: var(--muted); font-size: 13px; }
tbody tr:not(.grp):hover td { background: color-mix(in srgb, var(--ink) 3%, transparent); }
.hit { color: var(--good); font-weight: 600; }
.none { color: var(--muted); }

/* product cards */
h2 { font-size: 18px; font-weight: 600; letter-spacing: -0.01em; margin: 40px 0 12px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 12px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; box-shadow: var(--shadow);
  padding: 18px 18px 10px; position: relative; transition: border-color .2s ease; }
.card:hover { border-color: var(--line-strong); }
.card.is-hit { border-color: color-mix(in srgb, var(--good) 50%, var(--line)); }
.card-head { display: grid; grid-template-columns: 1fr auto; gap: 4px 16px; align-items: start; }
.card h3 { font-size: 16px; font-weight: 600; margin: 0; }
.card h3 a { text-decoration: none; }
.card h3 a:hover { text-decoration: underline; text-underline-offset: 3px; text-decoration-color: var(--line-strong); }
.card .shop { color: var(--muted); font-size: 14px; margin: 2px 0 0; }
.card .now { font-size: 24px; font-weight: 600; text-align: right; line-height: 1.15; }
.card .delta { font-size: 13px; color: var(--ink-2); text-align: right; margin-top: 4px; }
.card .delta.hit { display: inline-block; padding: 2px 9px; border-radius: 999px; background: var(--good-soft); }
.plot { position: relative; height: 180px; margin-top: 14px; }
.plot svg { display: block; width: 100%; height: 100%; overflow: visible; }
.empty { height: 180px; margin: 14px 0 8px; display: grid; place-items: center; text-align: center; padding: 0 24px;
  color: var(--muted); font-size: 14px; border-radius: 10px; border: 1px dashed var(--line-strong); }
.tick { fill: var(--muted); font-size: 11px; font-family: "Fira Code Variable", ui-monospace, monospace; }
.tip { position: absolute; pointer-events: none; background: var(--raised); border: 1px solid var(--line-strong);
  border-radius: 10px; padding: 8px 11px; font-size: 13px; box-shadow: var(--shadow); white-space: nowrap; display: none; z-index: 1; }
.tip strong { display: block; font-size: 15px; font-weight: 600; }
.tip span { color: var(--ink-2); }

footer { margin-top: 48px; border-top: 1px solid var(--line); color: var(--muted); font-size: 13px; }
footer p { max-width: 70ch; margin: 0 auto; padding: 20px 16px 28px; text-align: center; line-height: 1.6; }

@media (max-width: 760px) {
  .stats { grid-template-columns: 1fr 1fr; }
  .stats .tile:nth-child(2) { grid-column: 1 / -1; order: -1; }
}
@media (max-width: 640px) {
  .range button { min-height: 40px; padding: 0 12px; }
  .brand { font-size: 16px; }
  .hide-sm { display: none; }
  th, td, caption { padding-left: 14px; padding-right: 14px; }
  .grid { grid-template-columns: 1fr; }
  .tile .v { font-size: 22px; }
}
@media (prefers-reduced-motion: no-preference) {
  .tile, .card { animation: rise .35s cubic-bezier(.2,.8,.2,1) both; animation-delay: calc(var(--i, 0) * 35ms); }
  @keyframes rise { from { opacity: 0; transform: translateY(8px); } }
}

/* colour scheme picker */
.tools { display: flex; align-items: center; gap: 8px; }
.pick { position: relative; }
.pick > button { font: inherit; font-size: 14px; font-weight: 500; min-height: 42px; padding: 0 12px 0 10px; border-radius: 999px;
  border: 1px solid var(--line); background: var(--surface); color: var(--ink-2); cursor: pointer; display: inline-flex; align-items: center; gap: 8px;
  transition: color .18s ease, border-color .18s ease; }
.pick > button:hover { color: var(--ink); border-color: var(--line-strong); }
.dots { display: inline-flex; }
.dots i { width: 12px; height: 12px; border-radius: 50%; border: 1.5px solid var(--surface); margin-left: -4px; }
.dots i:first-child { margin-left: 0; box-shadow: 0 0 0 1px var(--line-strong); }
.menu { position: absolute; right: 0; top: calc(100% + 8px); width: 272px; padding: 6px; border-radius: 14px; z-index: 20;
  background: var(--raised); border: 1px solid var(--line-strong); box-shadow: var(--shadow); }
.menu[hidden] { display: none; }
.menu button { width: 100%; display: flex; align-items: center; gap: 10px; min-height: 42px; padding: 0 10px; border: 0; border-radius: 10px;
  background: transparent; color: var(--ink); font: inherit; font-size: 14px; text-align: left; cursor: pointer; }
.menu button:hover { background: color-mix(in srgb, var(--ink) 6%, transparent); }
.menu button[aria-checked="true"] { background: color-mix(in srgb, var(--series) 14%, transparent); font-weight: 500; }
.menu .sw { display: inline-flex; flex: none; border-radius: 6px; overflow: hidden; border: 1px solid var(--line-strong); }
.menu .sw i { width: 12px; height: 22px; }
.menu .sw.auto { width: 50px; height: 24px; background: linear-gradient(135deg, #eef2f7 50%, #0f172a 50%); }
.menu .ck { margin-left: auto; font-size: 13px; color: var(--muted); font-weight: 400; }
@media (max-width: 640px) { .pick .lbl { display: none; } .pick > button { padding: 0 11px; } .bar .wrap { gap: 8px; } .range button { padding: 0 10px; } }
</style>
</head>
<body>
<header class="bar">
  <div class="wrap">
    <span class="brand">Preisalarm</span>
    <div class="tools">
      <div class="range" role="group" aria-label="Zeitraum der Diagramme">
        <button type="button" data-range="86400000">24 Std.</button>
        <button type="button" data-range="604800000">7 Tage</button>
        <button type="button" data-range="0" aria-pressed="true">Alles</button>
      </div>
      <div class="pick">
        <button type="button" id="pickBtn" aria-haspopup="true" aria-expanded="false" aria-controls="pickMenu" aria-label="Farbschema wählen">
          <span class="dots" aria-hidden="true"><i style="background: var(--page)"></i><i style="background: var(--series)"></i><i style="background: var(--good)"></i></span>
          <span class="lbl">Farben</span>
        </button>
        <div class="menu" id="pickMenu" role="radiogroup" aria-label="Farbschema" hidden></div>
      </div>
    </div>
  </div>
</header>
<main class="wrap">
  <div id="alert" class="alert" role="alert" hidden></div>
  <section class="stats" id="stats" aria-label="Status"></section>

  <div id="summary" class="summary"></div>

  <div id="charts"></div>

</main>
<footer>
  <p>Günstigstes Angebot der erlaubten Shops, nur Produktpreis ohne Versand. Der Lieferstatus wird nicht
  berücksichtigt, er steht in der Push-Nachricht. Quellen: Geizhals.de und Alternate, aktualisiert bei jedem Abruf.</p>
</footer>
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
  let tileIndex = 0;
  const tile = (cls, k, v, s) => {
    const t = el("div", { class: "tile" + (cls ? " " + cls : ""), style: "--i:" + tileIndex++ });
    t.append(el("div", { class: "k" }, k));
    const vv = el("div", { class: "v" }); typeof v === "string" ? (vv.textContent = v) : vv.append(...v); t.append(vv);
    if (s) t.append(el("div", { class: "s" }, s));
    return t;
  };

  // ---------- token expiry warning (viewer's clock, so it also shows once the page stopped updating) ----------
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

  // ---------- status tiles ----------
  const stats = document.getElementById("stats");
  const priced = DATA.cards.filter(c => c.current != null && c.target);
  const hits = DATA.cards.filter(isHit);
  stats.append(tile(hits.length ? "good" : "", "Am Ziel",
    [document.createTextNode(String(hits.length)), el("small", {}, " von " + DATA.cards.length)],
    hits.length ? hits.map(c => c.label).join(", ") : "Noch kein Produkt"));
  const closest = priced.filter(c => !isHit(c)).sort((a, b) => (a.current - a.target) / a.target - (b.current - b.target) / b.target)[0];
  stats.append(closest
    ? tile("", "Am nächsten dran", closest.label, fmtWhole(closest.current - closest.target) + " über dem Ziel von " + fmtEur(closest.target))
    : tile("", "Am nächsten dran", "-", "Keine weiteren Preise"));
  const ageMin = Math.max(0, Math.round((Date.now() - DATA.generated) / 60000));
  const ageText = ageMin < 1 ? "gerade eben" : ageMin < 60 ? "vor " + ageMin + " Min." : ageMin < 48 * 60 ? "vor " + Math.round(ageMin / 60) + " Std." : "vor " + Math.round(ageMin / 1440) + " Tagen";
  const stale = ageMin > 120;  // runs every 15-30 min; 2 h without an update means something is broken
  stats.append(tile(stale ? "stale" : "", "Letzter Abruf", ageText,
    stale ? "Länger keine Aktualisierung. Läuft der Abruf noch?" : fDateTime.format(DATA.generated)));

  // ---------- summary: one table per category, same column widths so the numbers line up ----------
  const summary = document.getElementById("summary");
  for (const g of DATA.groups) {
    const cards = DATA.cards.filter(c => c.group === g);
    if (!cards.length) continue;
    const panel = el("section", { class: "panel" });
    const table = el("table");
    const cap = el("caption", {}, DATA.groups.length > 1 ? g : "Übersicht");
    cap.append(el("span", {}, cards.length === 1 ? "1 Produkt" : cards.length + " Produkte"));
    const cg = el("colgroup");
    cg.append(el("col", { class: "c-name" }), el("col", { class: "c-num" }), el("col", { class: "c-num" }), el("col", { class: "c-num hide-sm" }));
    const thead = el("thead"); const hr = el("tr");
    hr.append(el("th", { scope: "col" }, "Produkt"), el("th", { scope: "col", class: "r" }, "Bestpreis"),
              el("th", { scope: "col", class: "r" }, "Zum Ziel"), el("th", { scope: "col", class: "r hide-sm" }, "Tiefstpreis"));
    thead.append(hr);
    const rows = el("tbody");
    table.append(cap, cg, thead, rows); panel.append(table); summary.append(panel);
    for (const c of cards) {
      const tr = el("tr");
      const name = el("td", { class: "name" });
      name.append(el("a", { href: c.url, target: "_blank", rel: "noopener" }, c.label));
      if (c.shop) name.append(el("small", {}, c.shop));
      const price = el("td", { class: "r" + (c.current == null ? " none" : " num") }, c.current != null ? fmtEur(c.current) : "kein Angebot");
      const dt = deltaText(c);
      const delta = el("td", { class: "r" + (isHit(c) ? " hit" : dt ? " num" : " none") },
        dt ? (isHit(c) ? "erreicht" : "+" + fmtWhole(c.current - c.target)) : "-");
      tr.append(name, price, delta, el("td", { class: "r num hide-sm" }, fmtEur(c.min)));
      rows.append(tr);
    }
  }

  // ---------- cards with charts ----------
  const charts = document.getElementById("charts");
  const plots = [];
  let i = 3;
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
    const W = plot.clientWidth || 320, H = 180, L = 54, R = 6, T = 8, B = 22;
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
    svg.append(svgEl("path", { d: d + `V${H - B}H${x(pts[0][0])}Z`, fill: "var(--series-fill)", stroke: "none" }));
    let targetLabel = null;
    if (c.target) {
      const hit = isHit(c);
      svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(c.target), y2: y(c.target),
        stroke: hit ? "var(--good)" : "var(--muted)", "stroke-width": 1.25, "stroke-dasharray": "4 4" }));
      targetLabel = svgEl("text", { x: W - R, y: y(c.target) - 6, "text-anchor": "end", class: "tick",
        stroke: "var(--surface)", "stroke-width": 4, "paint-order": "stroke", "stroke-linejoin": "round" });
      if (hit) targetLabel.setAttribute("style", "fill: var(--good)");
      targetLabel.textContent = "Ziel " + fmtEur(c.target);
    }
    svg.append(svgEl("path", { d, fill: "none", stroke: "var(--series)", "stroke-width": 2, "stroke-linejoin": "round" }));
    const lp = pts[pts.length - 1];
    svg.append(svgEl("circle", { cx: x(lp[0]), cy: y(lp[1]), r: 3.5, fill: "var(--series)", stroke: "var(--surface)", "stroke-width": 2 }));
    if (targetLabel) svg.append(targetLabel);
    const cross = svgEl("line", { y1: T, y2: H - B, stroke: "var(--line-strong)", "stroke-width": 1, visibility: "hidden" });
    const dot = svgEl("circle", { r: 4.5, fill: "var(--series)", stroke: "var(--surface)", "stroke-width": 2, visibility: "hidden" });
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


  // ---------- colour scheme picker ----------
  const pickBtn = document.getElementById("pickBtn"), menu = document.getElementById("pickMenu");
  let current = "auto"; try { current = localStorage.getItem("preisalarm-theme") || "auto"; } catch (e) {}
  if (!THEMES[current]) current = "auto";
  const buildMenu = () => {
    menu.replaceChildren();
    for (const [key, th] of Object.entries(THEMES)) {
      const b = el("button", { type: "button", role: "radio", "aria-checked": String(key === current) });
      const sw = el("span", { class: "sw" + (th.mode === "auto" ? " auto" : ""), "aria-hidden": "true" });
      if (th.mode !== "auto") for (const k of ["page", "surface", "series", "good"]) sw.append(el("i", { style: "background:" + th.c[k] }));
      b.append(sw, el("span", {}, th.name));
      if (key === current) b.append(el("span", { class: "ck" }, "aktiv"));
      b.addEventListener("click", () => {
        current = key; applyTheme(key);
        try { key === "auto" ? localStorage.removeItem("preisalarm-theme") : localStorage.setItem("preisalarm-theme", key); } catch (e) {}
        buildMenu(); menu.querySelector('[aria-checked="true"]').focus();
      });
      menu.append(b);
    }
  };
  const openMenu = v => { menu.hidden = !v; pickBtn.setAttribute("aria-expanded", String(v));
    if (v) { buildMenu(); menu.querySelector('[aria-checked="true"]').focus(); } };
  pickBtn.addEventListener("click", () => openMenu(menu.hidden));
  document.addEventListener("click", e => { if (!menu.hidden && !e.target.closest(".pick")) openMenu(false); });
  document.addEventListener("keydown", e => {
    if (menu.hidden) return;
    if (e.key === "Escape") { openMenu(false); pickBtn.focus(); }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const items = [...menu.querySelectorAll("button")], k = items.indexOf(document.activeElement);
      items[(k + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length].focus(); e.preventDefault();
    }
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (current === "auto") applyTheme("auto"); });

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
