"""GitHub repos via search API."""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import List

import requests

from config import GITHUB_TOKEN_ENV, Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "GitHub"
SOURCE_KEY = "github"
API_URL = "https://api.github.com/search/repositories"


def _headers():
    token = os.environ.get(GITHUB_TOKEN_ENV)
    h = {"Accept": "application/vnd.github+json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def fetch(topic: Topic, max_results: int = 80) -> List[dict]:
    """Search GitHub for repos matching topic keywords."""
    results = []
    seen = set()
    cutoff = datetime.now(timezone.utc) - timedelta(days=365)
    cutoff_str = cutoff.strftime("%Y-%m-%d")

    for query in topic.search_queries[:6]:
        params = {
            "q": f"{query} created:>{cutoff_str}",
            "sort": "stars",
            "order": "desc",
            "per_page": min(30, max_results),
        }
        try:
            resp = requests.get(API_URL, headers=_headers(), params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            log.warning("GitHub search failed for %r: %s", query, e)
            continue

        for item in data.get("items", []):
            full_name = item.get("full_name", "")
            if full_name in seen:
                continue
            seen.add(full_name)

            title = item.get("full_name", "")
            desc = item.get("description") or ""
            extra = " ".join(item.get("topics", []))
            stars = item.get("stargazers_count", 0)
            forks = item.get("forks_count", 0)
            created = _parse_dt(item.get("created_at"))
            updated = _parse_dt(item.get("updated_at"))

            rel = keyword_score(title, f"{desc} {extra}", topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = popularity_score(stars=stars)
            rec = recency_bonus(created)

            results.append({
                "title": title,
                "description": desc[:300],
                "url": item.get("html_url", ""),
                "source": SOURCE_NAME,
                "source_key": SOURCE_KEY,
                "stars": stars,
                "forks": forks,
                "downloads": 0,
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
