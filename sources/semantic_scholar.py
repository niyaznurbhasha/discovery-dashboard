"""Semantic Scholar — papers with citation counts and influence metrics."""

import logging
import time as _time
from datetime import datetime, timezone
from typing import List

import requests

from config import Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "S2"
SOURCE_KEY = "semantic_scholar"

BASE_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
FIELDS = "title,abstract,citationCount,influentialCitationCount,url,openAccessPdf,publicationDate,year"

# Rate limit: 1 request per second (unauthenticated)
_last_request_time = 0.0


def _rate_limit():
    global _last_request_time
    elapsed = _time.time() - _last_request_time
    if elapsed < 1.0:
        _time.sleep(1.0 - elapsed)
    _last_request_time = _time.time()


def _parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def fetch(topic: Topic, max_results: int = 60) -> List[dict]:
    """Search Semantic Scholar for papers matching topic keywords."""
    results = []
    seen = set()

    current_year = datetime.now(timezone.utc).year

    for query in topic.search_queries[:5]:
        _rate_limit()
        params = {
            "query": query,
            "fields": FIELDS,
            "limit": 50,
            "year": f"{current_year - 1}-{current_year}",
            "fieldsOfStudy": "Computer Science",
        }
        try:
            resp = requests.get(BASE_URL, params=params, timeout=15)
            if resp.status_code == 429:
                log.warning("S2 rate limited, backing off")
                _time.sleep(5)
                continue
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            log.warning("S2 search failed for %r: %s", query, e)
            continue

        for paper in data.get("data", []):
            pid = paper.get("paperId", "")
            if not pid or pid in seen:
                continue
            seen.add(pid)

            title = paper.get("title") or ""
            abstract = paper.get("abstract") or ""
            citations = int(paper.get("citationCount") or 0)
            influential = int(paper.get("influentialCitationCount") or 0)
            published = _parse_dt(paper.get("publicationDate"))
            url = paper.get("url") or ""

            # Open access PDF link if available
            pdf_info = paper.get("openAccessPdf") or {}
            pdf_url = pdf_info.get("url", "")

            rel = keyword_score(title, abstract, topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            # Citations as popularity — influential citations weighted 5x
            pop = popularity_score(
                likes=citations,
                score_points=influential * 5,
            )
            rec = recency_bonus(published)

            results.append({
                "title": title[:200],
                "description": abstract[:300],
                "url": url or f"https://www.semanticscholar.org/paper/{pid}",
                "source": SOURCE_NAME,
                "source_key": SOURCE_KEY,
                "stars": 0,
                "forks": 0,
                "downloads": 0,
                "likes": citations,
                "comments": influential,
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
