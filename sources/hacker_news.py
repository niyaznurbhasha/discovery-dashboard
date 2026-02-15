"""Hacker News via Algolia API."""

import logging
import time
from datetime import datetime, timezone
from typing import List

import requests

from config import Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "HN"
SOURCE_KEY = "hacker_news"
API_URL = "https://hn.algolia.com/api/v1/search"


def _ts_to_dt(ts):
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc)
    except Exception:
        return None


def _parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def fetch(topic: Topic, max_results: int = 60) -> List[dict]:
    """Search Hacker News for stories matching topic keywords."""
    results = []
    seen = set()
    # Only stories from last year with at least 20 points
    cutoff = int(time.time()) - 365 * 86400

    for query in topic.search_queries[:5]:
        params = {
            "query": query,
            "tags": "story",
            "numericFilters": f"points>20,created_at_i>{cutoff}",
            "hitsPerPage": 30,
        }
        try:
            resp = requests.get(API_URL, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            log.warning("HN search failed for %r: %s", query, e)
            continue

        for hit in data.get("hits", []):
            oid = hit.get("objectID", "")
            if oid in seen:
                continue
            seen.add(oid)

            title = hit.get("title") or ""
            story_text = hit.get("story_text") or ""
            points = int(hit.get("points") or 0)
            comments = int(hit.get("num_comments") or 0)
            created = _parse_dt(hit.get("created_at"))
            url = hit.get("url") or f"https://news.ycombinator.com/item?id={oid}"

            rel = keyword_score(title, story_text, topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = popularity_score(score_points=points, comments=comments)
            rec = recency_bonus(created)

            results.append({
                "title": title[:200],
                "description": "",
                "url": url,
                "source": SOURCE_NAME,
                "source_key": SOURCE_KEY,
                "stars": 0,
                "forks": 0,
                "downloads": 0,
                "likes": 0,
                "comments": comments,
                "score_points": points,
                "created": created.isoformat() if created else "",
                "updated": "",
                "relevance": rel,
                "popularity": pop,
                "recency": rec,
                "final_score": final_score(rel, pop, rec),
            })

        if len(results) >= max_results:
            break

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
