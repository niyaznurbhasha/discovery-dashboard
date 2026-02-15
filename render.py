"""HTML dashboard generator — single-page static HTML with embedded CSS/JS.

Features:
- Topic/time/source filters, search, sortable columns
- Watchlist: bookmark items, add notes/tags, export to JSONL
- Top picks summary, show-more pagination, hover descriptions
- All state persisted in localStorage
"""

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from config import TOPICS

_HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{3,8}$')


def _safe_color(color: str, fallback: str = "#475569") -> str:
    """Validate that a color value is a safe hex code."""
    return color if _HEX_COLOR_RE.match(color) else fallback

OUTPUT_DIR = Path(__file__).parent / "output"

SOURCE_COLORS = {
    "GitHub": "#24292e",
    "HF Model": "#ff9d00",
    "HF Dataset": "#e67700",
    "HF Space": "#fbbf24",
    "Papers": "#8b5cf6",
    "HN": "#ff6600",
    "Reddit": "#ff4500",
    "Civitai": "#2563eb",
    "Dev.to": "#0a0a0a",
    "RSS": "#059669",
    "arXiv": "#b31b1b",
    "S2": "#1857b6",
}

# Source keys → display label, and default on/off
SOURCE_META = [
    ("github", "GitHub", True),
    ("huggingface", "HF", True),
    ("hf_papers", "Papers", True),
    ("semantic_scholar", "S2", True),
    ("hacker_news", "HN", True),
    ("civitai", "Civitai", True),
    ("rss_feeds", "RSS", True),
    ("arxiv", "arXiv", False),
    ("devto", "Dev.to", False),
    ("reddit", "Reddit", False),
]

# Color palette for dynamically generated topic tabs
_TOPIC_PALETTE = [
    "#3b82f6", "#10b981", "#f59e0b", "#a78bfa", "#ef4444",
    "#06b6d4", "#f97316", "#ec4899", "#84cc16", "#6366f1",
]


def _build_topic_meta() -> Dict[str, tuple]:
    """Build topic slug → (label, color) from config.TOPICS."""
    meta = {}
    for i, (slug, topic) in enumerate(TOPICS.items()):
        color = _TOPIC_PALETTE[i % len(_TOPIC_PALETTE)]
        meta[slug] = (topic.name, color)
    return meta


def render(all_results: Dict[str, List[dict]], output_path: Path = None) -> Path:
    if output_path is None:
        output_path = OUTPUT_DIR / "dashboard.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    topic_meta = _build_topic_meta()

    items_json = []
    for topic_slug, results in all_results.items():
        for r in results:
            items_json.append({
                "topic": topic_slug,
                "title": r.get("title", ""),
                "description": r.get("description", ""),
                "url": r.get("url", ""),
                "source": r.get("source", ""),
                "source_key": r.get("source_key", ""),
                "score": round(r.get("final_score", 0), 1),
                "downloads": r.get("downloads", 0),
                "stars": r.get("stars", 0),
                "likes": r.get("likes", 0),
                "comments": r.get("comments", 0),
                "score_points": r.get("score_points", 0),
                "created": r.get("created", ""),
                "curated": r.get("curated", False),
            })

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    data_js = json.dumps(items_json, ensure_ascii=False, default=str)

    # Build source checkbox HTML
    source_checks_html = ""
    for key, label, default_on in SOURCE_META:
        checked_cls = " checked" if default_on else ""
        checked_attr = " checked" if default_on else ""
        source_checks_html += (
            f'<label class="source-check{checked_cls}" data-source="{key}">'
            f'<input type="checkbox"{checked_attr}/>{label}</label>'
        )
    source_defaults_js = json.dumps({k: on for k, _, on in SOURCE_META})

    # Build dynamic topic buttons HTML
    topic_btns_html = '<button class="btn active" data-topic="all">All Topics</button>'
    for slug, (label, _color) in topic_meta.items():
        topic_btns_html += f'<button class="btn" data-topic="{html.escape(slug)}">{html.escape(label)}</button>'

    # Build JS constants for topics
    topic_labels_js = json.dumps({slug: label for slug, (label, _) in topic_meta.items()})
    topic_colors_js = json.dumps({slug: _safe_color(color) for slug, (_, color) in topic_meta.items()})
    topic_slugs_js = json.dumps(list(topic_meta.keys()))

    # Build category tooltip
    topic_names = ", ".join(label for label, _ in topic_meta.values())
    category_tooltip = f"Interest area: {topic_names}"

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Discovery Dashboard</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #e2e8f0; }}
.header {{ background: #1e293b; padding: 16px 24px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #334155; }}
.header h1 {{ font-size: 20px; font-weight: 600; }}
.header .meta {{ font-size: 13px; color: #94a3b8; display: flex; gap: 16px; align-items: center; }}
.controls {{ background: #1e293b; padding: 12px 24px; border-bottom: 1px solid #334155; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }}
.btn-group {{ display: flex; gap: 2px; }}
.btn {{ padding: 6px 14px; font-size: 13px; border: 1px solid #475569; background: #1e293b; color: #cbd5e1; border-radius: 4px; cursor: pointer; transition: all 0.15s; white-space: nowrap; }}
.btn:hover {{ background: #334155; }}
.btn.active {{ background: #3b82f6; border-color: #3b82f6; color: #fff; }}
.btn.watchlist-btn {{ border-color: #eab308; color: #eab308; }}
.btn.watchlist-btn.active {{ background: #eab308; border-color: #eab308; color: #0f172a; }}
.btn.export-btn {{ border-color: #059669; color: #059669; margin-left: 8px; }}
.btn.export-btn:hover {{ background: #059669; color: #fff; }}
.btn.refresh-btn {{ border-color: #3b82f6; color: #3b82f6; }}
.btn.refresh-btn:hover:not(:disabled) {{ background: #3b82f6; color: #fff; }}
.btn.refresh-btn:disabled {{ opacity: 0.4; cursor: not-allowed; }}
.btn.refresh-btn.refreshing {{ border-color: #f59e0b; color: #f59e0b; cursor: wait; }}
.btn.show-more {{ display: block; margin: 16px auto; padding: 8px 32px; font-size: 14px; border: 1px solid #475569; background: #1e293b; color: #cbd5e1; border-radius: 6px; cursor: pointer; }}
.btn.show-more:hover {{ background: #334155; }}
.search-box {{ padding: 6px 12px; font-size: 13px; border: 1px solid #475569; background: #0f172a; color: #e2e8f0; border-radius: 4px; width: 260px; }}
.search-box::placeholder {{ color: #64748b; }}
.count {{ font-size: 13px; color: #94a3b8; margin-left: auto; }}
/* Top Picks */
.picks {{ padding: 16px 24px; display: flex; gap: 20px; flex-wrap: wrap; border-bottom: 1px solid #334155; background: #0f172a; }}
.pick-group {{ flex: 1; min-width: 220px; }}
.pick-label {{ font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px; }}
.pick-cards {{ display: flex; flex-direction: column; gap: 6px; }}
.pick-card {{ display: block; padding: 8px 10px; background: #1e293b; border-radius: 6px; border: 1px solid #334155; text-decoration: none; color: #e2e8f0; transition: border-color 0.15s; }}
.pick-card:hover {{ border-color: #60a5fa; }}
.pick-title {{ font-size: 13px; font-weight: 500; margin-bottom: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
.pick-meta {{ display: flex; align-items: center; gap: 8px; }}
.pick-score {{ font-size: 12px; color: #94a3b8; }}
/* Table */
table {{ width: 100%; border-collapse: collapse; }}
thead th {{ position: sticky; top: 0; background: #1e293b; padding: 10px 12px; text-align: left; font-size: 13px; font-weight: 600; color: #94a3b8; border-bottom: 2px solid #334155; cursor: pointer; user-select: none; white-space: nowrap; }}
thead th:hover {{ color: #e2e8f0; }}
thead th .arrow {{ font-size: 10px; margin-left: 4px; }}
tbody tr {{ border-bottom: 1px solid #1e293b; }}
tbody tr:hover {{ background: #1e293b; }}
tbody tr.bookmarked {{ background: #1a1a2e; }}
td {{ padding: 8px 12px; font-size: 13px; vertical-align: top; }}
td a {{ color: #60a5fa; text-decoration: none; }}
td a:hover {{ text-decoration: underline; }}
.badge {{ display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; color: #fff; }}
.metric {{ color: #94a3b8; }}
.metric-val {{ color: #cbd5e1; font-weight: 500; }}
.desc {{ color: #64748b; font-size: 12px; max-width: 400px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-height: 0; opacity: 0; transition: max-height 0.2s, opacity 0.2s; }}
tr:hover .desc {{ max-height: 40px; opacity: 1; }}
.curated-tag {{ font-size: 10px; color: #059669; margin-left: 6px; }}
.no-results {{ text-align: center; padding: 40px; color: #64748b; font-size: 15px; }}
.star {{ cursor: pointer; font-size: 16px; color: #475569; transition: color 0.15s; user-select: none; }}
.star:hover {{ color: #eab308; }}
.star.on {{ color: #eab308; }}
.note-row {{ background: #1a1a2e; }}
.note-row td {{ padding: 4px 12px 8px 52px; }}
.note-input {{ width: 100%; padding: 4px 8px; font-size: 12px; border: 1px solid #334155; background: #0f172a; color: #e2e8f0; border-radius: 3px; }}
.note-input::placeholder {{ color: #475569; }}
.tag-list {{ display: inline-flex; gap: 4px; margin-left: 8px; }}
.tag {{ display: inline-block; padding: 1px 6px; border-radius: 8px; font-size: 10px; background: #334155; color: #94a3b8; }}
.wl-count {{ background: #eab308; color: #0f172a; border-radius: 8px; padding: 0 6px; font-size: 11px; font-weight: 600; margin-left: 4px; }}
/* Source checkboxes */
.source-checks {{ display: flex; flex-wrap: wrap; gap: 4px; }}
.source-check {{ display: flex; align-items: center; gap: 4px; padding: 4px 10px; font-size: 12px; border: 1px solid #475569; border-radius: 4px; cursor: pointer; user-select: none; transition: all 0.15s; color: #94a3b8; background: #0f172a; }}
.source-check:hover {{ border-color: #64748b; color: #cbd5e1; }}
.source-check input {{ display: none; }}
.source-check.checked {{ background: #1e293b; border-color: #3b82f6; color: #e2e8f0; }}
</style>
</head>
<body>

<div class="header">
  <h1>Discovery Dashboard</h1>
  <div class="meta">
    <span>Last refresh: {html.escape(now_str)}</span>
    <button class="btn refresh-btn" id="refresh-btn" title="Fetch fresh data from all sources (once per day)">Refresh</button>
    <button class="btn export-btn" id="export-btn" title="Export watchlist to JSONL">Export Watchlist</button>
  </div>
</div>

<div class="picks" id="picks"></div>

<div class="controls">
  <div class="btn-group" id="topic-btns">
    {topic_btns_html}
  </div>
  <button class="btn watchlist-btn" id="watchlist-btn" data-topic="watchlist">Watchlist <span class="wl-count" id="wl-count">0</span></button>
</div>
<div class="controls">
  <div class="btn-group" id="time-btns">
    <button class="btn" data-time="today">Today</button>
    <button class="btn" data-time="week">Week</button>
    <button class="btn active" data-time="month">Month</button>
    <button class="btn" data-time="3months">3M</button>
    <button class="btn" data-time="6months">6M</button>
    <button class="btn" data-time="year">1Y</button>
    <button class="btn" data-time="all">All</button>
  </div>
  <div class="source-checks" id="source-checks">
    {source_checks_html}
  </div>
  <input class="search-box" id="search" placeholder="Search titles and descriptions..." />
  <div class="count" id="count"></div>
</div>

<table>
<thead>
  <tr>
    <th style="width:36px; cursor:default" title="Bookmark this item to your watchlist"></th>
    <th data-col="idx" style="width:36px" title="Row number">#</th>
    <th data-col="title" title="Click to sort by title">Title</th>
    <th data-col="topic" style="width:100px" title="{html.escape(category_tooltip)}">Category</th>
    <th data-col="source" style="width:80px" title="Where this was found: GitHub, HuggingFace, Papers, Hacker News, Reddit, Civitai, Dev.to, or RSS">Source</th>
    <th data-col="score" style="width:70px" title="Combined score = keyword relevance + popularity (stars/downloads) + recency bonus. Higher = more relevant to your interests.">Score</th>
    <th data-col="metric1" style="width:70px" title="Downloads (HuggingFace, Civitai) or Stars (GitHub). Dash means not available for this source.">DL / &#9733;</th>
    <th data-col="metric2" style="width:70px" title="Points (Hacker News, Reddit), Likes (HuggingFace, Dev.to), or Comments. Dash means not available.">Pts / &#9829;</th>
    <th data-col="created" style="width:80px" title="When this item was published or created. Hover for relative time.">Date</th>
  </tr>
</thead>
<tbody id="tbody"></tbody>
</table>
<div class="no-results" id="no-results" style="display:none">No results match your filters.</div>
<button class="btn show-more" id="show-more" style="display:none">Show more</button>

<script>
const DATA = {data_js};
const COLORS = {json.dumps({k: _safe_color(v) for k, v in SOURCE_COLORS.items()})};
const TIME_MS = {{today:864e5,week:6048e5,month:2592e6,"3months":7776e6,"6months":15552e6,year:31536e6,all:Infinity}};
const TOPIC_LABELS = {topic_labels_js};
const TOPIC_COLORS = {topic_colors_js};
const LS_KEY = "dd_watchlist";
const PAGE_SIZE = 50;

// --- Watchlist persistence (localStorage) ---
function loadWL() {{
  try {{ return JSON.parse(localStorage.getItem(LS_KEY)) || {{}}; }}
  catch {{ return {{}}; }}
}}
function saveWL(wl) {{ localStorage.setItem(LS_KEY, JSON.stringify(wl)); updateWLCount(); }}
function itemKey(d) {{ return d.url || (d.source + ":" + d.title); }}
let WL = loadWL();

function updateWLCount() {{
  const n = Object.keys(WL).length;
  document.getElementById("wl-count").textContent = n;
}}

function toggleBookmark(d) {{
  const k = itemKey(d);
  if (WL[k]) {{ delete WL[k]; }}
  else {{ WL[k] = {{ bookmarked_at: new Date().toISOString(), notes: "", tags: [] }}; }}
  saveWL(WL);
  renderTable();
}}

function updateNote(d, val) {{
  const k = itemKey(d);
  if (!WL[k]) return;
  WL[k].notes = val;
  saveWL(WL);
}}

function updateTags(d, val) {{
  const k = itemKey(d);
  if (!WL[k]) return;
  WL[k].tags = val.split(",").map(t => t.trim()).filter(Boolean);
  saveWL(WL);
}}

// --- State ---
const SOURCE_DEFAULTS = {source_defaults_js};
let activeSources = new Set(Object.keys(SOURCE_DEFAULTS).filter(k => SOURCE_DEFAULTS[k]));
let curTopic = "all", curTime = "month", curSearch = "", sortCol = "score", sortDir = -1;
let visibleCount = PAGE_SIZE;

function fmtNum(n) {{
  n = parseInt(n) || 0;
  if (n === 0) return "-";
  if (n >= 1e6) return (n/1e6).toFixed(1)+"M";
  if (n >= 1e3) return (n/1e3).toFixed(1)+"k";
  return n.toString();
}}

function relTime(iso) {{
  if (!iso) return "";
  try {{
    const ms = Date.now() - new Date(iso).getTime();
    if (ms < 36e5) return Math.floor(ms/6e4)+"m ago";
    if (ms < 864e5) return Math.floor(ms/36e5)+"h ago";
    if (ms < 264e7) return Math.floor(ms/864e5)+"d ago";
    if (ms < 316e8) return Math.floor(ms/264e7)+"mo ago";
    return Math.floor(ms/316e8)+"y ago";
  }} catch {{ return ""; }}
}}

function metricPrimary(d) {{
  if (d.downloads > 0) return fmtNum(d.downloads);
  if (d.stars > 0) return fmtNum(d.stars);
  return "-";
}}

function metricSecondary(d) {{
  if (d.score_points > 0) return fmtNum(d.score_points);
  if (d.likes > 0) return fmtNum(d.likes);
  if (d.comments > 0) return fmtNum(d.comments);
  return "-";
}}

function filterAndSort() {{
  const now = Date.now();
  const maxAge = TIME_MS[curTime] || Infinity;
  const isWL = curTopic === "watchlist";

  let items = DATA.filter(d => {{
    const k = itemKey(d);
    if (isWL && !WL[k]) return false;
    if (!isWL && curTopic !== "all" && d.topic !== curTopic) return false;
    if (!activeSources.has(d.source_key)) return false;
    if (curSearch) {{
      const q = curSearch.toLowerCase();
      const noteText = (WL[itemKey(d)]||{{}}).notes || "";
      if (!(d.title||"").toLowerCase().includes(q) && !(d.description||"").toLowerCase().includes(q) && !noteText.toLowerCase().includes(q)) return false;
    }}
    if (maxAge < Infinity && d.created) {{
      const age = now - new Date(d.created).getTime();
      if (age > maxAge) return false;
    }}
    return true;
  }});

  items.sort((a, b) => {{
    let va, vb;
    switch(sortCol) {{
      case "score": va = a.score; vb = b.score; break;
      case "metric1": va = (a.downloads||0)+(a.stars||0); vb = (b.downloads||0)+(b.stars||0); break;
      case "metric2": va = (a.score_points||0)+(a.likes||0); vb = (b.score_points||0)+(b.likes||0); break;
      case "created": va = a.created||""; vb = b.created||""; return sortDir * va.localeCompare(vb) * -1;
      case "topic": va = a.topic||""; vb = b.topic||""; return sortDir * va.localeCompare(vb);
      case "source": va = a.source||""; vb = b.source||""; return sortDir * va.localeCompare(vb);
      case "title": va = a.title||""; vb = b.title||""; return sortDir * va.localeCompare(vb);
      default: va = a.score; vb = b.score;
    }}
    return sortDir * ((va||0) - (vb||0));
  }});
  return items;
}}

let renderedItems = [];

function renderTable() {{
  const items = filterAndSort();
  renderedItems = items;
  const tbody = document.getElementById("tbody");
  const noRes = document.getElementById("no-results");
  const countEl = document.getElementById("count");
  const showMore = document.getElementById("show-more");
  const isWL = curTopic === "watchlist";
  countEl.textContent = items.length + " results";

  if (items.length === 0) {{
    tbody.innerHTML = "";
    noRes.style.display = "";
    showMore.style.display = "none";
    noRes.textContent = isWL ? "No bookmarked items yet. Click the star on any row to bookmark it." : "No results match your filters.";
    return;
  }}
  noRes.style.display = "none";

  const limit = Math.min(items.length, visibleCount);
  showMore.style.display = items.length > limit ? "" : "none";
  showMore.textContent = "Show more (" + (items.length - limit) + " remaining)";

  let h = "";
  for (let i = 0; i < limit; i++) {{
    const d = items[i];
    const k = itemKey(d);
    const isBookmarked = !!WL[k];
    const bg = COLORS[d.source] || "#475569";
    const curated = d.curated ? '<span class="curated-tag">[curated]</span>' : '';
    const desc = d.description ? '<div class="desc">' + d.description.replace(/</g,"&lt;") + '</div>' : '';
    const starCls = isBookmarked ? "star on" : "star";
    const wlMeta = WL[k] || {{}};
    const tagsHtml = (wlMeta.tags||[]).length ? '<span class="tag-list">' + (wlMeta.tags||[]).map(t => '<span class="tag">'+t.replace(/</g,"&lt;")+'</span>').join("") + '</span>' : '';

    h += '<tr class="' + (isBookmarked ? "bookmarked" : "") + '">'
      + '<td><span class="' + starCls + '" data-idx="' + i + '">&#9733;</span></td>'
      + '<td style="color:#64748b">' + (i+1) + '</td>'
      + '<td><a href="' + (d.url||"#").replace(/"/g,"&quot;") + '" target="_blank" rel="noreferrer">' + (d.title||"").replace(/</g,"&lt;") + '</a>' + curated + tagsHtml + desc + '</td>'
      + '<td><span class="badge" style="background:' + (TOPIC_COLORS[d.topic]||"#475569") + '">' + (TOPIC_LABELS[d.topic]||d.topic||"").replace(/</g,"&lt;") + '</span></td>'
      + '<td><span class="badge" style="background:' + bg + '">' + (d.source||"").replace(/</g,"&lt;") + '</span></td>'
      + '<td class="metric-val">' + d.score + '</td>'
      + '<td class="metric">' + metricPrimary(d) + '</td>'
      + '<td class="metric">' + metricSecondary(d) + '</td>'
      + '<td class="metric">' + relTime(d.created) + '</td>'
      + '</tr>';

    if (isWL && isBookmarked) {{
      h += '<tr class="note-row"><td colspan="9">'
        + '<input class="note-input" data-idx="' + i + '" data-field="notes" placeholder="Add notes..." value="' + ((wlMeta.notes||"").replace(/"/g,"&quot;")) + '" />'
        + ' <input class="note-input" data-idx="' + i + '" data-field="tags" placeholder="Tags (comma-separated)" value="' + ((wlMeta.tags||[]).join(", ").replace(/"/g,"&quot;")) + '" style="width:300px; margin-left:8px;" />'
        + '</td></tr>';
    }}
  }}
  tbody.innerHTML = h;
}}

// --- Event delegation ---
document.getElementById("tbody").addEventListener("click", e => {{
  const star = e.target.closest(".star");
  if (star) {{
    const idx = parseInt(star.dataset.idx);
    if (renderedItems[idx]) toggleBookmark(renderedItems[idx]);
  }}
}});

document.getElementById("tbody").addEventListener("change", e => {{
  const input = e.target.closest(".note-input");
  if (!input) return;
  const idx = parseInt(input.dataset.idx);
  const field = input.dataset.field;
  const d = renderedItems[idx];
  if (!d) return;
  if (field === "notes") updateNote(d, input.value);
  if (field === "tags") updateTags(d, input.value);
}});

document.getElementById("tbody").addEventListener("blur", e => {{
  const input = e.target.closest(".note-input");
  if (!input) return;
  const idx = parseInt(input.dataset.idx);
  const field = input.dataset.field;
  const d = renderedItems[idx];
  if (!d) return;
  if (field === "notes") updateNote(d, input.value);
  if (field === "tags") updateTags(d, input.value);
}}, true);

// Show more button
document.getElementById("show-more").addEventListener("click", () => {{
  visibleCount += PAGE_SIZE;
  renderTable();
}});

// Topic buttons
function setupBtnGroup(containerId, key, setter) {{
  document.getElementById(containerId).addEventListener("click", e => {{
    const btn = e.target.closest(".btn");
    if (!btn) return;
    if (containerId === "topic-btns") {{
      document.querySelectorAll("#topic-btns .btn, #watchlist-btn").forEach(b => b.classList.remove("active"));
    }} else {{
      document.querySelectorAll("#" + containerId + " .btn").forEach(b => b.classList.remove("active"));
    }}
    btn.classList.add("active");
    visibleCount = PAGE_SIZE;
    setter(btn.dataset[key]);
    renderTable();
  }});
}}
setupBtnGroup("topic-btns", "topic", v => {{ curTopic = v; renderPicks(); }});
setupBtnGroup("time-btns", "time", v => {{ curTime = v; renderPicks(); }});

// Source checkboxes
document.getElementById("source-checks").addEventListener("click", e => {{
  const label = e.target.closest(".source-check");
  if (!label) return;
  const key = label.dataset.source;
  const cb = label.querySelector("input");
  cb.checked = !cb.checked;
  if (cb.checked) {{
    activeSources.add(key);
    label.classList.add("checked");
  }} else {{
    activeSources.delete(key);
    label.classList.remove("checked");
  }}
  visibleCount = PAGE_SIZE;
  renderPicks();
  renderTable();
}});

// Watchlist button
document.getElementById("watchlist-btn").addEventListener("click", e => {{
  document.querySelectorAll("#topic-btns .btn").forEach(b => b.classList.remove("active"));
  const btn = document.getElementById("watchlist-btn");
  btn.classList.toggle("active");
  curTopic = btn.classList.contains("active") ? "watchlist" : "all";
  if (curTopic === "all") document.querySelector('#topic-btns .btn[data-topic="all"]').classList.add("active");
  visibleCount = PAGE_SIZE;
  renderPicks();
  renderTable();
}});

// Search
document.getElementById("search").addEventListener("input", e => {{
  curSearch = e.target.value;
  visibleCount = PAGE_SIZE;
  renderTable();
}});

// Sort headers
document.querySelectorAll("thead th").forEach(th => {{
  th.addEventListener("click", () => {{
    const col = th.dataset.col;
    if (!col || col === "idx") return;
    if (sortCol === col) sortDir *= -1;
    else {{ sortCol = col; sortDir = -1; }}
    document.querySelectorAll("thead th .arrow").forEach(a => a.remove());
    const arrow = document.createElement("span");
    arrow.className = "arrow";
    arrow.textContent = sortDir > 0 ? "\\u25B2" : "\\u25BC";
    th.appendChild(arrow);
    renderTable();
  }});
}});

// Export watchlist as JSONL download
document.getElementById("export-btn").addEventListener("click", () => {{
  const lines = [];
  for (const d of DATA) {{
    const k = itemKey(d);
    if (!WL[k]) continue;
    const entry = {{...d, ...WL[k]}};
    lines.push(JSON.stringify(entry));
  }}
  if (lines.length === 0) {{ alert("Watchlist is empty. Bookmark items first."); return; }}
  const blob = new Blob([lines.join("\\n") + "\\n"], {{type: "application/jsonl"}});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "watchlist_" + new Date().toISOString().slice(0,10) + ".jsonl";
  a.click();
  URL.revokeObjectURL(a.href);
}});

// --- Dynamic Top Picks (respects time + source filters) ---
function renderPicks() {{
  const now = Date.now();
  const maxAge = TIME_MS[curTime] || Infinity;
  const picksEl = document.getElementById("picks");
  const slugs = {topic_slugs_js};
  const labels = TOPIC_LABELS;
  const colors = TOPIC_COLORS;
  let html = '<div style="width:100%;font-size:13px;font-weight:600;color:#64748b;margin-bottom:4px;">Top Picks</div>';
  for (const slug of slugs) {{
    let items = DATA.filter(d => {{
      if (d.topic !== slug) return false;
      if (!activeSources.has(d.source_key)) return false;
      if (maxAge < Infinity && d.created) {{
        if (now - new Date(d.created).getTime() > maxAge) return false;
      }}
      return true;
    }});
    items.sort((a,b) => b.score - a.score);
    items = items.slice(0, 3);
    if (items.length === 0) continue;
    let cards = "";
    for (const d of items) {{
      const t = (d.title||"").replace(/</g,"&lt;").slice(0,60);
      const u = (d.url||"#").replace(/"/g,"&quot;");
      const s = (d.source||"").replace(/</g,"&lt;");
      const bg = COLORS[d.source] || "#475569";
      cards += '<a class="pick-card" href="'+u+'" target="_blank" rel="noreferrer"><div class="pick-title">'+t+'</div><div class="pick-meta"><span class="badge" style="background:'+bg+'">'+s+'</span> <span class="pick-score">'+d.score+'</span></div></a>';
    }}
    html += '<div class="pick-group"><div class="pick-label" style="color:'+colors[slug]+'">'+labels[slug]+'</div><div class="pick-cards">'+cards+'</div></div>';
  }}
  picksEl.innerHTML = html;
}}

// --- Refresh button (once per day, requires --serve mode) ---
const REFRESH_LS_KEY = "dd_last_refresh";
const REFRESH_PORT = 5111;
const refreshBtn = document.getElementById("refresh-btn");

function checkRefreshState() {{
  const last = localStorage.getItem(REFRESH_LS_KEY) || "";
  const today = new Date().toISOString().slice(0, 10);
  if (last === today) {{
    refreshBtn.disabled = true;
    refreshBtn.textContent = "Refreshed today";
    refreshBtn.title = "Already refreshed today. Come back tomorrow.";
  }}
}}

refreshBtn.addEventListener("click", async () => {{
  const today = new Date().toISOString().slice(0, 10);
  const last = localStorage.getItem(REFRESH_LS_KEY) || "";
  if (last === today) {{
    refreshBtn.disabled = true;
    refreshBtn.textContent = "Refreshed today";
    return;
  }}
  refreshBtn.disabled = true;
  refreshBtn.classList.add("refreshing");
  refreshBtn.textContent = "Refreshing...";
  try {{
    const resp = await fetch("http://localhost:" + REFRESH_PORT + "/api/refresh");
    const data = await resp.json();
    if (resp.ok) {{
      localStorage.setItem(REFRESH_LS_KEY, today);
      refreshBtn.textContent = "Done! Reloading...";
      setTimeout(() => location.reload(), 500);
    }} else if (resp.status === 429) {{
      localStorage.setItem(REFRESH_LS_KEY, today);
      refreshBtn.textContent = "Refreshed today";
      refreshBtn.title = "Already refreshed today.";
    }} else {{
      refreshBtn.textContent = "Error — retry later";
      refreshBtn.classList.remove("refreshing");
      setTimeout(() => {{ refreshBtn.disabled = false; refreshBtn.textContent = "Refresh"; refreshBtn.classList.remove("refreshing"); }}, 3000);
    }}
  }} catch (e) {{
    refreshBtn.classList.remove("refreshing");
    refreshBtn.disabled = false;
    refreshBtn.textContent = "Refresh";
    alert("Could not connect to local server.\\nRun: python dashboard.py --serve");
  }}
}});

checkRefreshState();
updateWLCount();
renderPicks();
renderTable();
</script>
</body>
</html>"""

    output_path.write_text(html_doc, encoding="utf-8")
    return output_path
