"""HuggingFace models, datasets, and spaces."""

import logging
from datetime import datetime, timezone
from typing import Any, List, Optional

from huggingface_hub import HfApi

from config import Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME_MODEL = "HF Model"
SOURCE_NAME_DATASET = "HF Dataset"
SOURCE_NAME_SPACE = "HF Space"
SOURCE_KEY = "huggingface"


def _safe_int(x: Any) -> int:
    try:
        return int(x or 0)
    except Exception:
        return 0


def _to_dt(x: Any) -> Optional[datetime]:
    if x is None:
        return None
    if isinstance(x, datetime):
        dt = x
    elif isinstance(x, str):
        try:
            dt = datetime.fromisoformat(x.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _search_items(api, kind, topic, max_per_query=30):
    """Search HF for models/datasets/spaces and yield (item, kind_label, url_prefix)."""
    func_map = {
        "model": (api.list_models, SOURCE_NAME_MODEL, "https://huggingface.co/"),
        "dataset": (api.list_datasets, SOURCE_NAME_DATASET, "https://huggingface.co/datasets/"),
        "space": (api.list_spaces, SOURCE_NAME_SPACE, "https://huggingface.co/spaces/"),
    }
    func, source_name, url_prefix = func_map[kind]
    for query in topic.search_queries[:5]:
        try:
            kwargs = {"search": query, "sort": "likes", "limit": max_per_query}
            if kind != "space":
                kwargs["sort"] = "downloads"
                kwargs["direction"] = -1
            items = func(**kwargs)
        except Exception as e:
            log.warning("HF %s search failed for %r: %s", kind, query, e)
            continue
        for item in items:
            yield item, source_name, url_prefix


def fetch(topic: Topic, max_results: int = 100) -> List[dict]:
    """Search HuggingFace for models, datasets, and spaces."""
    api = HfApi()
    results = []
    seen = set()

    for kind in ("model", "dataset", "space"):
        for item, source_name, url_prefix in _search_items(api, kind, topic):
            repo_id = getattr(item, "id", None) or getattr(item, "repo_id", None) or ""
            if not repo_id or repo_id in seen:
                continue
            seen.add(repo_id)

            tags = list(getattr(item, "tags", []) or [])
            tag_text = " ".join(tags)
            downloads = _safe_int(getattr(item, "downloads", 0))
            likes = _safe_int(getattr(item, "likes", 0))
            last_mod = _to_dt(
                getattr(item, "lastModified", None) or getattr(item, "last_modified", None)
            )

            rel = keyword_score(repo_id, tag_text, topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = popularity_score(downloads=downloads, likes=likes)
            rec = recency_bonus(last_mod)

            results.append({
                "title": repo_id,
                "description": "",
                "url": f"{url_prefix}{repo_id}",
                "source": source_name,
                "source_key": SOURCE_KEY,
                "stars": 0,
                "forks": 0,
                "downloads": downloads,
                "likes": likes,
                "comments": 0,
                "score_points": 0,
                "created": last_mod.isoformat() if last_mod else "",
                "updated": "",
                "relevance": rel,
                "popularity": pop,
                "recency": rec,
                "final_score": final_score(rel, pop, rec),
            })

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
