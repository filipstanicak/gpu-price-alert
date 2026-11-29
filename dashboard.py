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
.card { cursor: pointer; }
.plot { position: relative; height: 180px; margin-top: 14px; }
.plot svg { display: block; width: 100%; height: 100%; overflow: visible; }
.plot.empty { margin-bottom: 8px; display: grid; place-items: center; text-align: center; padding: 0 24px;
  color: var(--muted); font-size: 14px; border-radius: 10px; border: 1px dashed var(--line-strong); }
.tick { fill: var(--muted); font-size: 11px; font-family: "Fira Code Variable", ui-monospace, monospace; }
.tip { position: absolute; pointer-events: none; background: var(--raised); border: 1px solid var(--line-strong);
  border-radius: 10px; padding: 8px 11px; font-size: 13px; box-shadow: var(--shadow); white-space: nowrap; display: none; z-index: 1; }
.tip strong { display: block; font-size: 15px; font-weight: 600; }
.tip span { display: block; color: var(--ink-2); }
.tip span.hit { color: var(--good); }
.card-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 8px; padding-top: 4px;
  border-top: 1px solid var(--line); font-size: 13px; color: var(--muted); }
.more { font: inherit; font-size: 14px; font-weight: 500; color: var(--ink-2); background: none; border: 0; min-height: 40px;
  padding: 0 2px 0 8px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; }
.card:hover .more, .more:hover { color: var(--ink); }
.ico { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; flex: none; }

/* detail view */
html:has(dialog[open]) { overflow: hidden; }
dialog.dlg { width: min(1100px, calc(100vw - 32px)); max-width: none; max-height: calc(100dvh - 32px); margin: auto; padding: 0;
  border: 1px solid var(--line-strong); border-radius: 16px; background: var(--surface); color: var(--ink);
  box-shadow: 0 30px 80px -24px rgba(0,0,0,0.6); overflow: auto; overscroll-behavior: contain; }
dialog.dlg::backdrop { background: rgba(2,6,23,0.6); -webkit-backdrop-filter: blur(6px); backdrop-filter: blur(6px); }
.dlg-in { padding: 0 24px 24px; }
.dlg-head { position: sticky; top: 0; z-index: 3; background: var(--surface); display: grid; grid-template-columns: 1fr auto auto;
  grid-template-areas: "title price nav"; gap: 8px 24px; align-items: center; padding: 18px 0 16px; border-bottom: 1px solid var(--line); }
.dlg-title { grid-area: title; min-width: 0; }
.eyebrow { margin: 0; font-size: 13px; color: var(--muted); }
.dlg-head h2 { margin: 2px 0 0; font-size: 22px; line-height: 1.25; }
.dlg-sub { margin: 2px 0 0; font-size: 14px; color: var(--ink-2); }
.dlg-price { grid-area: price; text-align: right; }
.dlg-price .now { font-size: 28px; font-weight: 600; line-height: 1.15; }
.dlg-price .delta { font-size: 13px; color: var(--ink-2); margin-top: 4px; }
.dlg-price .delta.hit { display: inline-block; padding: 2px 9px; border-radius: 999px; background: var(--good-soft); color: var(--good); font-weight: 500; }
.dlg-nav { grid-area: nav; display: flex; gap: 6px; }
.icon-btn { width: 42px; height: 42px; border-radius: 999px; border: 1px solid var(--line); background: var(--raised); color: var(--ink);
  display: grid; place-items: center; cursor: pointer; transition: border-color .18s ease; }
.icon-btn:hover { border-color: var(--line-strong); }
.dlg-tools { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 12px; margin: 18px 0 4px; }
.dlg-tools .range { overflow-x: auto; max-width: 100%; }
.range button.reset { display: inline-flex; align-items: center; gap: 4px; background: color-mix(in srgb, var(--series) 16%, transparent); color: var(--ink); }
.range button.reset .ico { width: 15px; height: 15px; }
.btn-link { display: inline-flex; align-items: center; gap: 6px; min-height: 42px; padding: 0 16px; border-radius: 999px; text-decoration: none;
  font-size: 14px; font-weight: 500; background: var(--ink); color: var(--page); }
.btn-link .ico { width: 16px; height: 16px; }
.plot.big { height: clamp(260px, 48vh, 460px); margin-top: 12px; }
.plot.big svg { touch-action: pan-y; cursor: crosshair; }
.plot.big .tick { font-size: 12px; }
.hint { margin: 8px 0 0; font-size: 13px; color: var(--muted); }
@media (hover: none) { .hint { display: none; } }
.sec { font-size: 15px; font-weight: 600; margin: 24px 0 10px; }
.sec span { font-weight: 400; color: var(--muted); margin-left: 6px; }
.mini { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
@media (min-width: 1000px) { .mini { grid-template-columns: repeat(6, 1fr); } }
.mini > div { border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; min-width: 0; }
.mini .k { font-size: 13px; color: var(--muted); }
.mini .v { font-size: 19px; font-weight: 600; margin-top: 2px; }
.mini .s { font-size: 13px; color: var(--ink-2); margin-top: 2px; overflow-wrap: anywhere; }
.dlg-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 12px; align-items: start; }
.sub-panel { border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
.sub-panel caption { padding: 12px 14px 2px; font-size: 15px; }
.sub-panel th, .sub-panel td { padding: 9px 14px; }
.sub-panel table { font-size: 14px; }
.meter { display: inline-block; width: 56px; height: 6px; border-radius: 999px; background: var(--line); vertical-align: middle; margin-right: 8px; overflow: hidden; }
.meter i { display: block; height: 100%; background: var(--series); border-radius: 999px; }
.dn { color: var(--ink); } .up { color: var(--muted); } .nw { white-space: nowrap; }
@media (max-width: 760px) { .dlg-cols { grid-template-columns: 1fr; } }
@media (max-width: 640px) {
  dialog.dlg { width: 100vw; height: 100dvh; max-height: 100dvh; border: 0; border-radius: 0; }
  .dlg-in { padding: 0 16px calc(24px + env(safe-area-inset-bottom)); }
  .dlg-head { grid-template-columns: 1fr auto; grid-template-areas: "title nav" "price price"; padding-top: 12px; }
  .dlg-price { text-align: left; display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
  .dlg-head h2 { font-size: 19px; }
  .dlg-nav { gap: 4px; }
  .mini { grid-template-columns: 1fr 1fr; }
  .meter { width: 32px; margin-right: 6px; }
}
@media (prefers-reduced-motion: no-preference) {
  dialog.dlg[open] { animation: pop .22s cubic-bezier(.2,.8,.2,1); }
  dialog.dlg[open]::backdrop { animation: fade .22s ease; }
  @keyframes pop { from { opacity: 0; transform: translateY(12px) scale(.985); } }
  @keyframes fade { from { opacity: 0; } }
}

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
<dialog class="dlg" id="dlg" aria-labelledby="dlgTitle">
  <div class="dlg-in">
    <header class="dlg-head">
      <div class="dlg-title"><p class="eyebrow" id="dlgGroup"></p><h2 id="dlgTitle"></h2><p class="dlg-sub" id="dlgSub"></p></div>
      <div class="dlg-price" id="dlgPrice"></div>
      <div class="dlg-nav">
        <button type="button" class="icon-btn" id="dlgPrev" aria-label="Vorheriges Produkt"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg></button>
        <button type="button" class="icon-btn" id="dlgNext" aria-label="Nächstes Produkt"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg></button>
        <button type="button" class="icon-btn" id="dlgClose" aria-label="Schließen" autofocus><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>
      </div>
    </header>
    <div class="dlg-tools">
      <div class="range" id="dlgRange" role="group" aria-label="Zeitraum"></div>
      <a class="btn-link" id="dlgLink" target="_blank" rel="noopener">Zum Angebot <svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg></a>
    </div>
    <div class="plot big" id="dlgPlot"></div>
    <p class="hint">Mit der Maus einen Bereich ziehen, um hineinzuzoomen, Doppelklick zeigt wieder alles. Pfeiltasten wechseln das Produkt, Esc schließt.</p>
    <h3 class="sec" id="dlgStatsTitle"></h3>
    <div class="mini" id="dlgStats"></div>
    <div class="dlg-cols">
      <section class="sub-panel"><table id="dlgShops"></table></section>
      <section class="sub-panel"><table id="dlgChanges"></table></section>
    </div>
  </div>
</dialog>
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
  const plots = [], order = [];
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
      const foot = el("div", { class: "card-foot" });
      foot.append(el("span", {}, (c.min != null ? "Tiefst " + fmtEur(c.min) : "") + (c.median != null ? " · Median 7 T " + fmtWhole(c.median) : "")));
      const more = el("button", { type: "button", class: "more", "aria-label": "Großer Verlauf: " + c.label });
      more.innerHTML = 'Details <svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>';
      foot.append(more);
      card.append(head, plot, foot); grid.append(card);
      card.addEventListener("click", e => { if (!e.target.closest("a")) openCard(c.id, "push"); });
      plots.push({ c, plot }); order.push(c);
    }
  }

  let range = 0;
  const niceStep = span => { const raw = span / 4, p = 10 ** Math.floor(Math.log10(raw)), n = raw / p;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p; };

  // ---------- chart engine (cards and detail view) ----------
  // A price holds from one observation until the next; the last one until the page was built.
  const fWeekDay = new Intl.DateTimeFormat("de-DE", { timeZone: TZ, weekday: "short", day: "2-digit", month: "2-digit" });
  const fPct = new Intl.NumberFormat("de-DE", { style: "percent", maximumFractionDigits: 0 });
  const eurDiff = d => fmtEur(Math.abs(Math.round(d * 100) / 100));
  const dur = ms => ms < 3600e3 ? Math.max(1, Math.round(ms / 60e3)) + " Min." : ms < 48 * 3600e3 ? Math.round(ms / 3600e3) + " Std." : Math.round(ms / 864e5) + " Tage";
  const period = s => s.open ? "seit " + fDateTime.format(s.from)
    : fDateTime.format(s.from) + " bis " + (fDay.format(s.from) === fDay.format(s.to) ? fTime.format(s.to) : fDateTime.format(s.to));

  function series(c, from, to) {
    const last = c.points.length ? c.points[c.points.length - 1][0] : 0;
    const end = to != null ? to : Math.max(DATA.generated, last);
    let prev = null; const pts = [];
    for (const p of c.points) {
      if (from != null && p[0] < from) { prev = p; continue; }
      if (p[0] > end) break;
      pts.push(p);
    }
    if (prev) pts.unshift([from, prev[1], prev[2]]);  // price that was valid when the range starts
    if (!pts.length) return null;
    const segs = [];
    for (const p of pts) {
      const l = segs[segs.length - 1];
      if (l && l.price === p[1] && l.shop === p[2]) continue;
      if (l) l.to = p[0];
      segs.push({ from: p[0], to: end, price: p[1], shop: p[2] });
    }
    segs[segs.length - 1].open = to == null;
    return { segs, t0: pts[0][0], t1: end };
  }

  function rangeStats(S, target) {
    let lo = S.segs[0], hi = S.segs[0], area = 0, under = 0, changes = 0;
    const shops = new Map();
    S.segs.forEach((s, k) => {
      const d = s.to - s.from;
      if (s.price < lo.price) lo = s;
      if (s.price > hi.price) hi = s;
      if (k && s.price !== S.segs[k - 1].price) changes++;
      area += s.price * d;
      if (target && s.price <= target) under += d;
      const e = shops.get(s.shop) || { shop: s.shop, time: 0, min: Infinity };
      e.time += d; e.min = Math.min(e.min, s.price); shops.set(s.shop, e);
    });
    const span = S.t1 - S.t0;
    const first = S.segs[0].price, last = S.segs[S.segs.length - 1].price;
    return { lo, hi, first, last, changes, span,
      avg: span > 0 ? area / span : last, under: span > 0 ? under / span : (target && last <= target ? 1 : 0),
      shops: [...shops.values()].map(e => ({ ...e, share: span > 0 ? e.time / span : 1 })).sort((a, b) => b.share - a.share) };
  }

  function chart(host, c, o) {
    host.replaceChildren(); host.classList.remove("empty");
    const S = series(c, o.from, o.to);
    if (!S) {
      host.classList.add("empty");
      host.textContent = c.points.length ? "Keine Preise in diesem Zeitraum" : "Noch kein Preisverlauf. Er beginnt mit dem ersten passenden Angebot.";
      return null;
    }
    const big = !!o.big, W = host.clientWidth || 320, H = host.clientHeight || 180;
    const L = big ? 66 : 54, R = big ? 14 : 6, T = big ? 14 : 8, B = big ? 28 : 22;
    const t1 = S.t1; let t0 = S.t0;
    if (t1 - t0 < 3600e3) t0 = t1 - 3600e3;
    const vals = S.segs.map(s => s.price).concat(c.target ? [c.target] : []);
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = Math.max(10, (hi - lo) * 0.08); lo -= pad; hi += pad;
    const step = niceStep(hi - lo); lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
    const x = t => L + (Math.max(t0, Math.min(t1, t)) - t0) / (t1 - t0) * (W - L - R);
    const y = v => T + (hi - v) / (hi - lo) * (H - T - B);
    const tAt = px => t0 + (Math.max(L, Math.min(W - R, px)) - L) / (W - L - R) * (t1 - t0);
    const lastSeg = S.segs[S.segs.length - 1];
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", tabindex: "0",
      "aria-label": `Preisverlauf ${c.label}: zuletzt ${fmtEur(lastSeg.price)}. Pfeiltasten zeigen einzelne Preise`
        + (o.onOpen ? ", Enter öffnet die große Ansicht." : ".") });
    for (let v = lo; v <= hi + 1e-6; v += step) {
      svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "var(--line)", "stroke-width": 1 }));
      const t = svgEl("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end", class: "tick" });
      t.textContent = fmtEur(v); svg.append(t);
    }
    const span = t1 - t0, fx = span <= 36 * 3600e3 ? fTime : big && span <= 4.5 * 864e5 ? fWeekDay : fDay;
    const n = Math.max(2, Math.min(big ? 8 : 5, Math.floor((W - L - R) / (fx === fWeekDay ? 140 : big ? 110 : 80))));
    for (let k = 0; k <= n; k++) {
      const tt = t0 + span * k / n;
      if (big && k > 0 && k < n) svg.append(svgEl("line", { x1: x(tt), x2: x(tt), y1: T, y2: H - B, stroke: "var(--line)", "stroke-width": 1 }));
      const t = svgEl("text", { x: x(tt), y: H - 6, "text-anchor": k === 0 ? "start" : k === n ? "end" : "middle", class: "tick" });
      t.textContent = fx.format(tt); svg.append(t);
    }
    // step line
    let d = `M${x(S.segs[0].from)},${y(S.segs[0].price)}`;
    for (let k = 1; k < S.segs.length; k++) d += `H${x(S.segs[k].from)}V${y(S.segs[k].price)}`;
    d += `H${x(t1)}`;
    svg.append(svgEl("path", { d: d + `V${H - B}H${x(S.segs[0].from)}Z`, fill: "var(--series-fill)", stroke: "none" }));
    const labels = [];
    const label = (tx, ty, text, anchor, color) => {
      const t = svgEl("text", { x: tx, y: ty, "text-anchor": anchor, class: "tick", stroke: "var(--surface)", "stroke-width": 4,
        "paint-order": "stroke", "stroke-linejoin": "round" });
      if (color) t.setAttribute("style", "fill: " + color);
      t.textContent = text; labels.push(t);
    };
    if (c.target) {
      const hit = isHit(c);
      svg.append(svgEl("line", { x1: L, x2: W - R, y1: y(c.target), y2: y(c.target),
        stroke: hit ? "var(--good)" : "var(--muted)", "stroke-width": 1.25, "stroke-dasharray": "4 4" }));
      label(W - R, y(c.target) - 6, "Ziel " + fmtEur(c.target), "end", hit ? "var(--good)" : null);
    }
    svg.append(svgEl("path", { d, fill: "none", stroke: "var(--series)", "stroke-width": big ? 2.25 : 2, "stroke-linejoin": "round" }));
    const hl = big ? svgEl("path", { fill: "none", stroke: "var(--series)", "stroke-width": 5, "stroke-linecap": "round", visibility: "hidden" }) : null;
    if (hl) svg.append(hl);
    svg.append(svgEl("circle", { cx: x(t1), cy: y(lastSeg.price), r: 3.5, fill: "var(--series)", stroke: "var(--surface)", "stroke-width": 2 }));
    if (big) {
      // mark the lowest price of the range (first time it occurred)
      const st = rangeStats(S, c.target), m = st.lo, mx = (x(m.from) + x(m.to)) / 2;
      if (S.segs.length > 1 && st.lo.price < st.hi.price) {
        svg.append(svgEl("circle", { cx: mx, cy: y(m.price), r: 4.5, fill: "var(--surface)", stroke: "var(--series)", "stroke-width": 2 }));
        // below the point unless that hits the bottom axis or the target label; then above
        const yb = y(m.price) + 19, ya = y(m.price) - 10, yt = c.target ? y(c.target) : -99;
        const ly = yb < H - B && Math.abs(yb - yt) > 14 && Math.abs(yb - (yt - 6)) > 14 ? yb : ya;
        label(Math.max(L + 40, Math.min(W - R - 40, mx)), ly, "Tiefst " + fmtEur(m.price), "middle");
      }
    }
    labels.forEach(t => svg.append(t));
    const cross = svgEl("line", { y1: T, y2: H - B, stroke: "var(--line-strong)", "stroke-width": 1, visibility: "hidden" });
    const hcross = big ? svgEl("line", { x1: L, x2: W - R, stroke: "var(--line-strong)", "stroke-width": 1, "stroke-dasharray": "2 3", visibility: "hidden" }) : null;
    const dot = svgEl("circle", { r: 4.5, fill: "var(--series)", stroke: "var(--surface)", "stroke-width": 2, visibility: "hidden" });
    const brush = svgEl("rect", { y: T, height: H - T - B, fill: "var(--series)", "fill-opacity": 0.14, stroke: "var(--series)", "stroke-opacity": 0.5, visibility: "hidden" });
    const hov = [cross, dot, hl, hcross].filter(Boolean);
    svg.append(...[cross, hcross, dot, brush].filter(Boolean));
    const tip = el("div", { class: "tip", role: "status" });
    host.append(svg, tip);

    const segAt = t => { let a = 0, b = S.segs.length - 1;
      while (a < b) { const m = (a + b + 1) >> 1; if (S.segs[m].from <= t) a = m; else b = m - 1; } return a; };
    let idx = S.segs.length - 1, drag = null;
    const show = (k, px) => {
      idx = Math.max(0, Math.min(S.segs.length - 1, k)); const s = S.segs[idx];
      const a = x(s.from), b = x(s.to), cx = px != null ? px : (a + b) / 2, cy = y(s.price);
      cross.setAttribute("x1", cx); cross.setAttribute("x2", cx);
      dot.setAttribute("cx", cx); dot.setAttribute("cy", cy);
      if (hl) hl.setAttribute("d", `M${a},${cy}H${b}`);
      if (hcross) { hcross.setAttribute("y1", cy); hcross.setAttribute("y2", cy); }
      hov.forEach(e => e.setAttribute("visibility", "visible"));
      const lines = [el("strong", { class: "num" }, fmtEur(s.price)), el("span", {}, s.shop), el("span", {}, period(s))];
      if (big && c.target) {
        const dd = s.price - c.target;
        lines.push(el("span", { class: dd <= 0 ? "hit" : "" }, dd <= 0 ? "Ziel erreicht" : fmtWhole(dd) + " über Ziel"));
      }
      tip.replaceChildren(...lines); tip.style.display = "block";
      const tw = tip.offsetWidth, th = tip.offsetHeight;
      tip.style.left = Math.max(0, Math.min(W - tw, cx - tw / 2)) + "px";
      tip.style.top = (cy - th - 14 < -8 ? cy + 16 : cy - th - 14) + "px";
    };
    const hide = () => { tip.style.display = "none"; hov.forEach(e => e.setAttribute("visibility", "hidden")); };
    const pxOf = e => { const r = svg.getBoundingClientRect(); return (e.clientX - r.left) * W / r.width; };
    const clampX = px => Math.max(L, Math.min(W - R, px));
    svg.addEventListener("pointermove", e => {
      const px = pxOf(e);
      if (drag != null) {
        const a = clampX(Math.min(drag, px)), b = clampX(Math.max(drag, px));
        brush.setAttribute("x", a); brush.setAttribute("width", b - a); brush.setAttribute("visibility", "visible");
      }
      show(segAt(tAt(px)), clampX(px));
    });
    svg.addEventListener("pointerdown", e => {
      const px = pxOf(e);
      show(segAt(tAt(px)), clampX(px));
      if (big && o.onZoom && e.pointerType === "mouse" && e.button === 0) { drag = px; svg.setPointerCapture(e.pointerId); e.preventDefault(); }
    });
    svg.addEventListener("pointerup", e => {
      if (drag == null) return;
      const px = pxOf(e), a = clampX(Math.min(drag, px)), b = clampX(Math.max(drag, px));
      drag = null; brush.setAttribute("visibility", "hidden");
      if (b - a > 12) { const ta = tAt(a), tb = tAt(b); if (tb - ta >= 30 * 60e3) o.onZoom(ta, tb); }
    });
    if (big && o.onZoom) svg.addEventListener("dblclick", () => o.onZoom(null));
    svg.addEventListener("pointerleave", () => { if (drag == null) hide(); });
    svg.addEventListener("focus", () => show(idx));
    svg.addEventListener("blur", hide);
    svg.addEventListener("keydown", e => {
      const keys = { ArrowLeft: idx - 1, ArrowRight: idx + 1, Home: 0, End: S.segs.length - 1 };
      if (e.key in keys) { show(keys[e.key]); e.preventDefault(); e.stopPropagation(); }
      else if (e.key === "Enter" && o.onOpen) { o.onOpen(); e.preventDefault(); }
    });
    return S;
  }

  const drawCard = ({ c, plot }) => chart(plot, c, { from: range ? DATA.generated - range : null, onOpen: () => openCard(c.id, "push") });

  // ---------- detail view ----------
  const $ = id => document.getElementById(id);
  const dlg = $("dlg"), dPlot = $("dlgPlot");
  const RANGES = [["24 Std.", 864e5], ["3 Tage", 3 * 864e5], ["7 Tage", 7 * 864e5], ["30 Tage", 30 * 864e5], ["Alles", 0]];
  let cur = null, dRange = 0, zoom = null, pushed = false, fromPop = false, lastFocus = null;

  function drawDetail() {
    if (!dlg.open || !cur) return null;
    const from = zoom ? zoom[0] : dRange ? DATA.generated - dRange : null;
    return chart(dPlot, cur, { big: true, from, to: zoom ? zoom[1] : null,
      onZoom: (a, b) => { zoom = a == null ? null : [a, b]; fill(); } });
  }

  function fill() {
    const c = cur;
    $("dlgGroup").textContent = c.group;
    $("dlgTitle").textContent = c.label;
    $("dlgSub").textContent = c.current != null ? "Günstigster Shop: " + c.shop : "Gerade kein Angebot";
    const pr = $("dlgPrice"); pr.replaceChildren(el("div", { class: "now num" }, c.current != null ? fmtEur(c.current) : "-"));
    const dt = deltaText(c);
    if (dt) pr.append(el("div", { class: "delta" + (isHit(c) ? " hit" : "") }, dt + (isHit(c) ? "" : " (Ziel " + fmtEur(c.target) + ")")));
    else if (c.target) pr.append(el("div", { class: "delta" }, "Ziel " + fmtEur(c.target)));
    $("dlgLink").href = c.url;

    const rg = $("dlgRange"); rg.replaceChildren();
    for (const [name, ms] of RANGES) {
      const b = el("button", { type: "button", "aria-pressed": String(!zoom && ms === dRange) }, name);
      b.addEventListener("click", () => { dRange = ms; zoom = null; fill(); });
      rg.append(b);
    }
    if (zoom) {
      const b = el("button", { type: "button", class: "reset", "aria-pressed": "true", "aria-label": "Auswahl zurücksetzen" });
      b.innerHTML = 'Auswahl <svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
      b.addEventListener("click", () => { zoom = null; fill(); });
      rg.append(b);
    }

    const S = drawDetail();
    const head = $("dlgStatsTitle"), mini = $("dlgStats"), shops = $("dlgShops"), changes = $("dlgChanges");
    mini.replaceChildren(); shops.replaceChildren(); changes.replaceChildren();
    if (!S) { head.textContent = ""; return; }
    const rname = zoom ? fDateTime.format(zoom[0]) + " bis " + fDateTime.format(zoom[1])
      : (RANGES.find(r => r[1] === dRange) || ["Alles"])[0];
    head.textContent = "Im Zeitraum"; head.append(el("span", {}, rname));
    const st = rangeStats(S, c.target);
    const m = (k, v, s) => { const d = el("div"); d.append(el("div", { class: "k" }, k), el("div", { class: "v num" }, v)); if (s) d.append(el("div", { class: "s" }, s)); return d; };
    const diff = st.last - st.first;
    mini.append(
      m("Tiefst", fmtEur(st.lo.price), fDateTime.format(st.lo.from) + ", " + st.lo.shop),
      m("Höchst", fmtEur(st.hi.price), fDateTime.format(st.hi.from)),
      m("Durchschnitt", fmtEur(Math.round(st.avg)), "gewichtet nach Dauer"),
      m("Veränderung", (diff > 0 ? "+" : diff < 0 ? "−" : "±") + eurDiff(diff),
        diff ? (diff < 0 ? "billiger" : "teurer") + " als zu Beginn (" + fPct.format(Math.abs(diff) / st.first) + ")" : "gleich wie zu Beginn"));
    if (c.target) mini.append(m("Unter Ziel", fPct.format(st.under), st.under ? "der Zeit am oder unter " + fmtEur(c.target) : "Ziel " + fmtEur(c.target) + " nie erreicht"));
    mini.append(m("Preiswechsel", String(st.changes), st.changes ? "im Schnitt alle " + dur(st.span / st.changes) : "Preis blieb gleich"));

    // which shop was cheapest, and for how long
    const cap1 = el("caption", {}, "Günstigster Shop"); cap1.append(el("span", {}, "Anteil der Zeit"));
    const h1 = el("tr"); h1.append(el("th", { scope: "col" }, "Shop"), el("th", { scope: "col" }, "Anteil"), el("th", { scope: "col", class: "r" }, "Bestpreis"));
    const b1 = el("tbody");
    for (const s of st.shops) {
      const tr = el("tr"), share = el("td", { class: "num nw" }), meter = el("span", { class: "meter", "aria-hidden": "true" });
      meter.append(el("i", { style: "width:" + Math.max(4, Math.round(s.share * 100)) + "%" }));
      share.append(meter, fPct.format(s.share));
      tr.append(el("td", {}, s.shop), share, el("td", { class: "r num" }, fmtEur(s.min)));
      b1.append(tr);
    }
    const th1 = el("thead"); th1.append(h1); shops.append(cap1, th1, b1);

    // latest price changes, newest first
    const cap2 = el("caption", {}, "Letzte Preiswechsel"); cap2.append(el("span", {}, S.segs.length > 12 ? "die neuesten 12" : ""));
    const h2 = el("tr"); h2.append(el("th", { scope: "col" }, "Zeit"), el("th", { scope: "col", class: "r" }, "Preis"),
      el("th", { scope: "col", class: "r" }, "Änderung"), el("th", { scope: "col", class: "hide-sm" }, "Shop"));
    const b2 = el("tbody");
    const list = S.segs.map((s, k) => ({ s, prev: S.segs[k - 1] })).slice(-12).reverse();
    for (const { s, prev } of list) {
      const tr = el("tr"), dd = prev ? s.price - prev.price : null;
      tr.append(el("td", {}, prev ? fDateTime.format(s.from) : "Beginn"), el("td", { class: "r num" }, fmtEur(s.price)),
        el("td", { class: "r num " + (dd < 0 ? "dn" : "up") }, dd == null ? "-" : dd === 0 ? "Shopwechsel" : (dd < 0 ? "↓ " : "↑ ") + eurDiff(dd)),
        el("td", { class: "hide-sm" }, s.shop));
      b2.append(tr);
    }
    const th2 = el("thead"); th2.append(h2); changes.append(cap2, th2, b2);
  }

  function openCard(id, mode) {
    const c = order.find(o => o.id === id); if (!c) return;
    if (c !== cur) zoom = null;
    cur = c;
    if (mode === "push") { history.pushState({ dlg: id }, "", "#" + id); pushed = true; }
    else if (mode === "replace") history.replaceState(history.state, "", "#" + id);
    if (!dlg.open) { lastFocus = document.activeElement; dlg.showModal(); }
    fill();
  }
  const stepCard = d => { const k = order.indexOf(cur); openCard(order[(k + d + order.length) % order.length].id, "replace"); };
  $("dlgPrev").addEventListener("click", () => stepCard(-1));
  $("dlgNext").addEventListener("click", () => stepCard(1));
  $("dlgClose").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });  // backdrop
  dlg.addEventListener("keydown", e => {
    if (e.target.closest("svg") || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "ArrowLeft") { stepCard(-1); e.preventDefault(); }
    if (e.key === "ArrowRight") { stepCard(1); e.preventDefault(); }
  });
  dlg.addEventListener("close", () => {
    if (!fromPop && location.hash) { if (pushed) history.back(); else history.replaceState(null, "", location.pathname + location.search); }
    pushed = false; fromPop = false;
    if (lastFocus && document.contains(lastFocus) && lastFocus.focus) lastFocus.focus();
  });
  addEventListener("popstate", () => {
    const id = decodeURIComponent(location.hash.slice(1));
    if (order.some(o => o.id === id)) openCard(id, "none");
    else if (dlg.open) { fromPop = true; dlg.close(); }
  });
  let dt2; new ResizeObserver(() => { clearTimeout(dt2); dt2 = setTimeout(drawDetail, 80); }).observe(dPlot);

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

  const drawAll = () => plots.forEach(drawCard);
  document.querySelectorAll(".range button").forEach(b => b.addEventListener("click", () => {
    range = Number(b.dataset.range);
    document.querySelectorAll(".range button").forEach(o => o.setAttribute("aria-pressed", String(o === b)));
    drawAll();
  }));
  let rt; new ResizeObserver(() => { clearTimeout(rt); rt = setTimeout(drawAll, 80); }).observe(charts);
  drawAll();
  // deep link: index.html#<product-id> opens that product's detail view
  const startId = decodeURIComponent(location.hash.slice(1));
  if (order.some(o => o.id === startId)) openCard(startId, "replace");
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
