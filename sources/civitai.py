"""Civitai — SD models, LoRAs, ControlNets."""

import logging
from datetime import datetime, timezone
from typing import List

import requests

from config import Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "Civitai"
SOURCE_KEY = "civitai"
API_URL = "https://civitai.com/api/v1/models"


def _parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def fetch(topic: Topic, max_results: int = 60) -> List[dict]:
    """Search Civitai for models matching topic keywords."""
    results = []
    seen = set()

    for query in topic.search_queries[:4]:
        params = {
            "query": query,
            "sort": "Most Downloaded",
            "period": "Month",
            "limit": 30,
        }
        try:
            resp = requests.get(API_URL, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            log.warning("Civitai search failed for %r: %s", query, e)
            continue

        for item in data.get("items", []):
            mid = str(item.get("id", ""))
            if mid in seen:
                continue
            seen.add(mid)

            name = item.get("name") or ""
            desc = item.get("description") or ""
            tags = item.get("tags") or []
            tag_text = " ".join(tags)
            model_type = item.get("type", "")

            stats = item.get("stats", {})
            downloads = int(stats.get("downloadCount", 0))
            rating = float(stats.get("rating", 0))
            rating_count = int(stats.get("ratingCount", 0))

            created = _parse_dt(item.get("createdAt"))
            updated = _parse_dt(item.get("updatedAt"))

            url = f"https://civitai.com/models/{mid}"

            rel = keyword_score(name, f"{desc} {tag_text}", topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = popularity_score(downloads=downloads, rating=rating, rating_count=rating_count)
            rec = recency_bonus(created)

            results.append({
                "title": f"{name} [{model_type}]" if model_type else name,
                "description": "",
                "url": url,
                "source": SOURCE_NAME,
                "source_key": SOURCE_KEY,
                "stars": 0,
                "forks": 0,
                "downloads": downloads,
                "likes": 0,
                "comments": 0,
                "score_points": 0,
                "created": created.isoformat() if created else "",
                "updated": updated.isoformat() if updated else "",
                "relevance": rel,
                "popularity": pop,
                "recency": rec,
                "final_score": final_score(rel, pop, rec),
            })

        if len(results) >= max_results:
            break

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
