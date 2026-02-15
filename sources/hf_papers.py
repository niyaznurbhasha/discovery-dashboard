"""HuggingFace Daily Papers — trending ML papers with upvotes, keywords, and summaries."""

import logging
from datetime import datetime, timedelta, timezone
from typing import List

import requests

from config import Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "Papers"
SOURCE_KEY = "hf_papers"
API_URL = "https://huggingface.co/api/daily_papers"


def _parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def fetch(topic: Topic, max_results: int = 80) -> List[dict]:
    """Fetch recent daily papers from HuggingFace, score against topic keywords."""
    results = []
    seen = set()

    # Fetch papers from last 14 days
    today = datetime.now(timezone.utc).date()
    dates = [(today - timedelta(days=i)).isoformat() for i in range(14)]

    for date_str in dates:
        try:
            resp = requests.get(API_URL, params={"date": date_str}, timeout=15)
            resp.raise_for_status()
            papers = resp.json()
        except Exception as e:
            log.warning("HF papers fetch failed for date %s: %s", date_str, e)
            continue

        for entry in papers:
            paper = entry.get("paper", {})
            pid = paper.get("id", "")
            if not pid or pid in seen:
                continue
            seen.add(pid)

            title = paper.get("title") or entry.get("title") or ""
            summary = paper.get("summary") or entry.get("summary") or ""
            ai_keywords = paper.get("ai_keywords") or []
            desc = f"{summary} {' '.join(ai_keywords)}"

            upvotes = int(paper.get("upvotes", 0) or 0)
            num_comments = int(entry.get("numComments", 0) or 0)
            published = _parse_dt(paper.get("publishedAt"))

            url = f"https://huggingface.co/papers/{pid}"

            rel = keyword_score(title, desc, topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = popularity_score(likes=upvotes, comments=num_comments)
            rec = recency_bonus(published)

            results.append({
                "title": title[:200],
                "description": summary[:300],
                "url": url,
                "source": SOURCE_NAME,
                "source_key": SOURCE_KEY,
                "stars": 0,
                "forks": 0,
                "downloads": 0,
                "likes": upvotes,
                "comments": num_comments,
                "score_points": 0,
                "created": published.isoformat() if published else "",
                "updated": "",
                "relevance": rel,
                "popularity": pop,
                "recency": rec,
                "final_score": final_score(rel, pop, rec),
            })

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
