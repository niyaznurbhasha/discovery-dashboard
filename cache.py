"""Simple JSON file cache with TTL."""

import json
import time
from pathlib import Path
from typing import Any, List, Optional

CACHE_DIR = Path(__file__).parent / "cache"


def _cache_path(source: str, topic_slug: str) -> Path:
    return CACHE_DIR / f"{source}_{topic_slug}.json"


def load(source: str, topic_slug: str, ttl: int = 3600) -> Optional[List[dict]]:
    """Return cached results if fresh (within TTL seconds), else None."""
    path = _cache_path(source, topic_slug)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    ts = data.get("timestamp", 0)
    if time.time() - ts > ttl:
        return None
    return data.get("results", [])


def save(source: str, topic_slug: str, results: List[dict]) -> None:
    """Write results to cache with current timestamp."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(source, topic_slug)
    payload = {"timestamp": time.time(), "results": results}
    path.write_text(json.dumps(payload, default=str, ensure_ascii=False), encoding="utf-8")
