#!/usr/bin/env python3
"""Discovery Dashboard — fetch trending repos, datasets, models, and papers.

Usage:
    python dashboard.py              # fetch all sources, render dashboard
    python dashboard.py --no-cache   # skip cache, force re-fetch
    python dashboard.py --serve      # start local server with refresh button
"""

import argparse
import json
import logging
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import cache
from config import DEFAULT_CACHE_TTL, SOURCE_DEFAULTS, TOPICS
from render import render
from sources import ALL_SOURCES

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("dashboard")


def fetch_source_topic(source_key: str, topic_slug: str, no_cache: bool = False) -> List[dict]:
    """Fetch results for one (source, topic) pair, using cache if fresh."""
    topic = TOPICS[topic_slug]
    module = ALL_SOURCES[source_key]

    if not no_cache:
        cached = cache.load(source_key, topic_slug, ttl=DEFAULT_CACHE_TTL)
        if cached is not None:
            log.info("  [cache hit] %s × %s → %d items", source_key, topic_slug, len(cached))
            return cached

    log.info("  [fetching] %s × %s ...", source_key, topic_slug)
    t0 = time.time()
    try:
        results = module.fetch(topic)
    except Exception as e:
        log.error("  [FAILED] %s × %s: %s", source_key, topic_slug, e)
        return []
    elapsed = time.time() - t0
    log.info("  [done] %s × %s → %d items (%.1fs)", source_key, topic_slug, len(results), elapsed)

    cache.save(source_key, topic_slug, results)
    return results


def run(topic_slugs: List[str], source_keys: List[str], no_cache: bool = False) -> Dict[str, List[dict]]:
    """Fetch all sources for all topics, return dict of topic → merged results."""
    all_results: Dict[str, List[dict]] = {slug: [] for slug in topic_slugs}

    pairs = [(sk, ts) for ts in topic_slugs for sk in source_keys]
    log.info("Fetching %d (source × topic) pairs across %d sources and %d topics",
             len(pairs), len(source_keys), len(topic_slugs))

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(fetch_source_topic, sk, ts, no_cache): (sk, ts)
            for sk, ts in pairs
        }
        for future in as_completed(futures):
            sk, ts = futures[future]
            try:
                items = future.result()
                all_results[ts].extend(items)
            except Exception as e:
                log.error("Unexpected error for %s × %s: %s", sk, ts, e)

    for slug in all_results:
        all_results[slug].sort(key=lambda r: r.get("final_score", 0), reverse=True)

    return all_results


REFRESH_STATE_FILE = Path(__file__).parent / "data" / "last_refresh.json"


def _read_refresh_state() -> dict:
    try:
        return json.loads(REFRESH_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_refresh_state(date_str: str):
    REFRESH_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    REFRESH_STATE_FILE.write_text(json.dumps({"last_refresh": date_str}), encoding="utf-8")


def _can_refresh_today() -> bool:
    state = _read_refresh_state()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return state.get("last_refresh") != today


def do_refresh() -> dict:
    """Run full fetch + render pipeline. Returns summary dict."""
    topic_slugs = list(TOPICS.keys())
    source_keys = list(ALL_SOURCES.keys())
    t0 = time.time()
    all_results = run(topic_slugs, source_keys, no_cache=True)
    total = sum(len(v) for v in all_results.values())
    path = render(all_results)
    elapsed = time.time() - t0
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    _write_refresh_state(today)
    log.info("Refresh complete: %d results in %.1fs", total, elapsed)
    return {"total": total, "elapsed": round(elapsed, 1), "date": today}


def serve(port: int = 5111):
    """Start a local HTTP server with a /refresh endpoint."""
    import http.server
    import json as _json
    import socketserver

    output_dir = Path(__file__).parent / "output"

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(output_dir), **kw)

        def do_GET(self):
            if self.path == "/api/refresh":
                self._handle_refresh()
            elif self.path == "/api/status":
                self._handle_status()
            else:
                super().do_GET()

        def _handle_refresh(self):
            if not _can_refresh_today():
                self._json_response(429, {"error": "Already refreshed today"})
                return
            try:
                summary = do_refresh()
                self._json_response(200, summary)
            except Exception as e:
                log.error("Refresh failed: %s", e)
                self._json_response(500, {"error": str(e)})

        def _handle_status(self):
            state = _read_refresh_state()
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            self._json_response(200, {
                "last_refresh": state.get("last_refresh", ""),
                "can_refresh": state.get("last_refresh") != today,
            })

        def _json_response(self, code, data):
            body = _json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            # Only allow same-origin requests (localhost)
            origin = self.headers.get("Origin", "")
            if origin.startswith("http://localhost:") or origin.startswith("http://127.0.0.1:"):
                self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *a):
            if "/api/" in (a[0] if a else ""):
                log.info(fmt, *a)

    with socketserver.TCPServer(("", port), Handler) as httpd:
        log.info("Serving dashboard at http://localhost:%d", port)
        log.info("Refresh endpoint: http://localhost:%d/api/refresh", port)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            log.info("Server stopped.")


def main() -> int:
    ap = argparse.ArgumentParser(description="Discovery Dashboard — trending repos, datasets, models, papers")
    ap.add_argument("--no-cache", action="store_true", help="Skip cache, force re-fetch")
    ap.add_argument("--output", type=str, default=None, help="Output HTML path")
    ap.add_argument("--serve", action="store_true", help="Start local server with refresh button support")
    ap.add_argument("--port", type=int, default=5111, help="Server port (default: 5111)")
    args = ap.parse_args()

    topic_slugs = list(TOPICS.keys())
    source_keys = list(ALL_SOURCES.keys())

    if args.serve:
        t0 = time.time()
        all_results = run(topic_slugs, source_keys, no_cache=args.no_cache)
        total = sum(len(v) for v in all_results.values())
        render(all_results)
        log.info("Initial render: %d results (%.1fs)", total, time.time() - t0)
        serve(port=args.port)
        return 0

    t0 = time.time()
    all_results = run(topic_slugs, source_keys, no_cache=args.no_cache)

    total = sum(len(v) for v in all_results.values())
    log.info("Total: %d results across %d topics", total, len(topic_slugs))

    out_path = Path(args.output) if args.output else None
    path = render(all_results, output_path=out_path)
    elapsed = time.time() - t0
    log.info("Dashboard written to %s (%.1fs total)", path, elapsed)

    print(f"\n{'='*60}")
    print(f"  Discovery Dashboard — {total} results")
    print(f"{'='*60}")
    for slug in topic_slugs:
        items = all_results[slug]
        topic = TOPICS[slug]
        sources_found = set(r.get("source_key", "") for r in items)
        print(f"  {topic.name:25s} {len(items):4d} items  ({', '.join(sorted(sources_found))})")
    print(f"{'='*60}")
    print(f"  Output: {path}")
    print(f"  Time:   {elapsed:.1f}s")
    print(f"\n  Open output/dashboard.html in your browser to view results.")
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
