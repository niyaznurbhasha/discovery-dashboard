"""Dev.to articles."""

import logging
from datetime import datetime, timezone
from typing import List

import requests

from config import Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "Dev.to"
SOURCE_KEY = "devto"
API_URL = "https://dev.to/api/articles"

def _tags_from_keywords(keywords: List[str], limit: int = 4) -> List[str]:
    """Derive dev.to search tags from topic keywords (lowercase, no spaces)."""
    tags = []
    for kw in keywords:
        tag = kw.lower().replace(" ", "").replace("-", "").replace("/", "")
        if len(tag) <= 20 and tag not in tags:
            tags.append(tag)
        if len(tags) >= limit:
            break
    return tags or ["machinelearning", "ai"]


def _parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def fetch(topic: Topic, max_results: int = 40) -> List[dict]:
    """Fetch top Dev.to articles for topic-relevant tags."""
    results = []
    seen = set()
    tags = _tags_from_keywords(topic.search_queries)

    for tag in tags[:3]:
        params = {"tag": tag, "top": 30, "per_page": 30}
        try:
            resp = requests.get(API_URL, params=params, timeout=15)
            resp.raise_for_status()
            articles = resp.json()
        except Exception as e:
            log.warning("Dev.to fetch failed for tag %r: %s", tag, e)
            continue

        for art in articles:
            aid = str(art.get("id", ""))
            if aid in seen:
                continue
            seen.add(aid)

            title = art.get("title") or ""
            desc = art.get("description") or ""
            tag_list = art.get("tag_list") or []
            if isinstance(tag_list, str):
                tag_list = tag_list.split(", ")
            tag_text = " ".join(tag_list)

            reactions = int(art.get("positive_reactions_count", 0))
            comments = int(art.get("comments_count", 0))
            published = _parse_dt(art.get("published_at"))
            url = art.get("url") or ""

            rel = keyword_score(title, f"{desc} {tag_text}", topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = popularity_score(score_points=reactions, comments=comments)
            rec = recency_bonus(published)

            results.append({
                "title": title[:200],
                "description": desc[:300],
                "url": url,
                "source": SOURCE_NAME,
                "source_key": SOURCE_KEY,
                "stars": 0,
                "forks": 0,
                "downloads": 0,
                "likes": reactions,
                "comments": comments,
                "score_points": reactions,
                "created": published.isoformat() if published else "",
                "updated": "",
                "relevance": rel,
                "popularity": pop,
                "recency": rec,
                "final_score": final_score(rel, pop, rec),
            })

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
