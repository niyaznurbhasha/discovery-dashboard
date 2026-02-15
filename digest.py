#!/usr/bin/env python3
"""Weekly auto-digest — fetches fresh data, diffs against last week, outputs markdown.

Usage:
    python digest.py                  # generate this week's digest
    python digest.py --no-fetch       # use cached data only (skip API calls)

Cron example (Monday 8am):
    0 8 * * 1 cd /path/to/discovery_dashboard && /path/to/conda/envs/discovery/bin/python digest.py

Outputs:
    data/digests/digest_YYYY-MM-DD.md
"""

import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("digest")

DIGEST_DIR = Path(__file__).parent / "data" / "digests"
SNAPSHOT_DIR = Path(__file__).parent / "data" / "snapshots"

# Import dashboard internals
import cache
from config import TOPICS, DEFAULT_CACHE_TTL
from sources import ALL_SOURCES


def fetch_all(no_fetch: bool = False) -> Dict[str, List[dict]]:
    """Fetch all sources for all topics. Reuses dashboard logic."""
    from dashboard import run
    source_keys = list(ALL_SOURCES.keys())
    topic_slugs = list(TOPICS.keys())
    return run(topic_slugs, source_keys, no_cache=not no_fetch)


def save_snapshot(results: Dict[str, List[dict]], date_str: str) -> Path:
    """Save a weekly snapshot for diffing."""
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SNAPSHOT_DIR / f"snapshot_{date_str}.json"
    path.write_text(json.dumps(results, default=str, ensure_ascii=False), encoding="utf-8")
    return path


def load_snapshot(date_str: str) -> Optional[Dict[str, List[dict]]]:
    """Load a previous snapshot by date."""
    path = SNAPSHOT_DIR / f"snapshot_{date_str}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def find_previous_snapshot() -> Optional[Dict[str, List[dict]]]:
    """Find the most recent snapshot before today."""
    if not SNAPSHOT_DIR.exists():
        return None
    today = datetime.now(timezone.utc).date()
    snapshots = sorted(SNAPSHOT_DIR.glob("snapshot_*.json"), reverse=True)
    for p in snapshots:
        date_str = p.stem.replace("snapshot_", "")
        try:
            snap_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            if snap_date < today:
                return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
    return None


def diff_results(
    current: Dict[str, List[dict]],
    previous: Optional[Dict[str, List[dict]]],
) -> Dict[str, dict]:
    """Compute new items, removed items, and top movers per topic."""
    diffs = {}
    for slug in current:
        cur_items = current[slug]
        prev_items = previous.get(slug, []) if previous else []

        cur_urls = {r.get("url", "") for r in cur_items if r.get("url")}
        prev_urls = {r.get("url", "") for r in prev_items if r.get("url")}

        new_urls = cur_urls - prev_urls
        removed_urls = prev_urls - cur_urls

        new_items = [r for r in cur_items if r.get("url") in new_urls]
        new_items.sort(key=lambda r: r.get("final_score", 0), reverse=True)

        diffs[slug] = {
            "total": len(cur_items),
            "new_count": len(new_urls),
            "removed_count": len(removed_urls),
            "new_items": new_items,
            "top_items": sorted(cur_items, key=lambda r: r.get("final_score", 0), reverse=True)[:10],
        }
    return diffs


def _friendly_metric(r: dict) -> str:
    """Return the most meaningful metric for an item as plain text."""
    dl = r.get("downloads", 0)
    stars = r.get("stars", 0)
    likes = r.get("likes", 0)
    pts = r.get("score_points", 0)
    comments = r.get("comments", 0)

    def fmt(n):
        if n >= 1_000_000: return f"{n / 1_000_000:.1f}M"
        if n >= 1_000: return f"{n / 1_000:.1f}k"
        return str(n)

    if stars:
        return f"{fmt(stars)} stars"
    if dl:
        return f"{fmt(dl)} downloads"
    if pts:
        return f"{fmt(pts)} points"
    if likes:
        return f"{fmt(likes)} likes"
    if comments:
        return f"{fmt(comments)} comments"
    return ""


def _link(r: dict, max_len: int = 70) -> str:
    """Format item as a markdown link."""
    title = r.get("title", "")[:max_len]
    url = r.get("url", "")
    return f"[{title}]({url})" if url else title


def _describe_item(r: dict) -> str:
    """One-line plain English description of an item."""
    source = r.get("source", "")
    metric = _friendly_metric(r)
    desc = r.get("description", "").strip()

    parts = [f"**{_link(r)}**"]
    # Add a short description snippet if available
    if desc:
        snippet = desc[:120].rstrip(".")
        # Cut at last space to avoid broken words
        if len(desc) > 120:
            snippet = snippet[:snippet.rfind(" ")] + "..."
        parts.append(f"— {snippet}")
    # Source and metric
    context = source
    if metric:
        context += f", {metric}"
    parts.append(f"({context})")
    return " ".join(parts)


def _topic_summary(slug: str, d: dict, has_prev: bool) -> str:
    """Generate a plain English paragraph for one topic."""
    topic = TOPICS[slug]
    total = d["total"]
    new_count = d["new_count"]
    new_items = d["new_items"]
    top_items = d["top_items"]

    lines = [f"### {topic.name}", ""]

    # Opening sentence
    if has_prev and new_count > 0:
        lines.append(f"{new_count} new items this week ({total} total).")
    else:
        lines.append(f"{total} items currently tracked.")

    # Highlight top new items (if we have a previous snapshot)
    highlights = new_items[:5] if (has_prev and new_items) else top_items[:5]
    label = "New highlights" if (has_prev and new_items) else "Top items right now"

    if highlights:
        lines.append("")
        lines.append(f"**{label}:**")
        lines.append("")
        for r in highlights:
            lines.append(f"- {_describe_item(r)}")

    # Note how many more new items beyond what we listed
    if has_prev and new_count > 5:
        lines.append(f"\nPlus {new_count - 5} more new items in the full dashboard.")

    lines.append("")
    return "\n".join(lines)


def generate_digest(
    results: Dict[str, List[dict]],
    previous: Optional[Dict[str, List[dict]]],
) -> str:
    """Generate a plain English digest."""
    today = datetime.now(timezone.utc).strftime("%B %d, %Y")
    diffs = diff_results(results, previous)
    has_prev = previous is not None

    total_all = sum(d["total"] for d in diffs.values())
    new_all = sum(d["new_count"] for d in diffs.values())
    topic_count = len(results)

    lines = [f"# Weekly Discovery Digest — {today}", ""]

    # Plain English intro
    if has_prev and new_all > 0:
        lines.append(
            f"This week we found **{new_all} new items** across {topic_count} interest areas "
            f"({total_all:,} total tracked). Here's what stood out."
        )
    else:
        lines.append(
            f"Tracking **{total_all:,} items** across {topic_count} interest areas. "
            f"Here are the current highlights."
        )
    lines.append("")

    # Per-topic summaries
    for slug in results:
        lines.append(_topic_summary(slug, diffs[slug], has_prev))

    # Overall top 10 across all topics
    all_items = []
    for slug, items in results.items():
        for r in items:
            all_items.append({**r, "topic": slug})
    all_items.sort(key=lambda r: r.get("final_score", 0), reverse=True)

    lines.append("### Top 10 Overall")
    lines.append("")
    topic_labels = {s: TOPICS[s].name for s in TOPICS}
    for i, r in enumerate(all_items[:10], 1):
        topic_label = topic_labels.get(r.get("topic", ""), "")
        lines.append(f"{i}. {_describe_item(r)} *[{topic_label}]*")
    lines.append("")

    # Footer
    lines.append("---")
    lines.append(
        f"*Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}. "
        f"Open the [dashboard](output/dashboard.html) for the full list with filters and search.*"
    )

    return "\n".join(lines)


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Weekly discovery digest")
    ap.add_argument("--no-fetch", action="store_true", help="Use cached data only")
    args = ap.parse_args()

    log.info("Fetching data...")
    results = fetch_all(no_fetch=args.no_fetch)

    total = sum(len(v) for v in results.values())
    log.info("Total: %d items", total)

    # Load previous snapshot for diffing
    previous = find_previous_snapshot()
    if previous:
        prev_total = sum(len(v) for v in previous.values())
        log.info("Found previous snapshot (%d items), will compute diff", prev_total)
    else:
        log.info("No previous snapshot found, first digest")

    # Save current snapshot
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    snap_path = save_snapshot(results, today)
    log.info("Snapshot saved: %s", snap_path)

    # Generate digest
    digest = generate_digest(results, previous)

    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    digest_path = DIGEST_DIR / f"digest_{today}.md"
    digest_path.write_text(digest, encoding="utf-8")
    log.info("Digest written: %s", digest_path)

    # Also print to stdout
    print(digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
