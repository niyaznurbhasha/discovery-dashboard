"""arXiv papers — comprehensive ML paper coverage via the arXiv API."""

import logging
import time as _time
from datetime import datetime, timedelta, timezone
from typing import List
from xml.etree import ElementTree
from xml.etree.ElementTree import ParseError

import requests

from config import Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "arXiv"
SOURCE_KEY = "arxiv"

BASE_URL = "http://export.arxiv.org/api/query"

# Core ML categories
CATEGORIES = [
    "cs.LG", "cs.CV", "cs.CL", "cs.AI", "stat.ML",
    "cs.SD", "cs.RO", "eess.AS", "cs.IR", "cs.GR",
]

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}

# Rate limit: 1 request per 3 seconds
_last_request_time = 0.0


def _rate_limit():
    global _last_request_time
    elapsed = _time.time() - _last_request_time
    if elapsed < 3.0:
        _time.sleep(3.0 - elapsed)
    _last_request_time = _time.time()


def _parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def fetch(topic: Topic, max_results: int = 80) -> List[dict]:
    """Fetch recent arXiv papers from ML categories, score against topic keywords."""
    results = []
    seen = set()

    # Build category query: cat:cs.LG OR cat:cs.CV OR ...
    cat_query = " OR ".join(f"cat:{c}" for c in CATEGORIES)

    # Fetch last 7 days, up to 300 papers per page
    total_to_fetch = 300
    start = 0
    page_size = 100

    while start < total_to_fetch:
        _rate_limit()
        params = {
            "search_query": cat_query,
            "start": start,
            "max_results": page_size,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        try:
            resp = requests.get(BASE_URL, params=params, timeout=30)
            resp.raise_for_status()
        except Exception as e:
            log.warning("arXiv fetch failed (start=%d): %s", start, e)
            break

        # Parse XML safely — disable entity expansion to prevent XXE attacks
        parser = ElementTree.XMLParser()
        parser.entity = {}  # reject all entity declarations
        try:
            root = ElementTree.fromstring(resp.content, parser=parser)
        except (ParseError, ElementTree.ParseError) as e:
            log.warning("arXiv XML parse failed (start=%d): %s", start, e)
            break
        entries = root.findall("atom:entry", ATOM_NS)

        if not entries:
            break

        for entry in entries:
            arxiv_id = (entry.findtext("atom:id", "", ATOM_NS) or "").strip()
            # Extract just the ID from the URL
            paper_id = arxiv_id.rsplit("/", 1)[-1] if arxiv_id else ""
            if not paper_id or paper_id in seen:
                continue
            seen.add(paper_id)

            title = (entry.findtext("atom:title", "", ATOM_NS) or "").strip().replace("\n", " ")
            summary = (entry.findtext("atom:summary", "", ATOM_NS) or "").strip().replace("\n", " ")
            published = _parse_dt(entry.findtext("atom:published", "", ATOM_NS))

            # Check recency — skip papers older than 7 days
            if published:
                age = datetime.now(timezone.utc) - published
                if age > timedelta(days=7):
                    continue

            # Get categories
            categories = [
                cat.get("term", "")
                for cat in entry.findall("atom:category", ATOM_NS)
            ]

            url = f"https://arxiv.org/abs/{paper_id}"

            rel = keyword_score(title, summary, topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = popularity_score()  # arXiv has no popularity metrics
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
                "likes": 0,
                "comments": 0,
                "score_points": 0,
                "created": published.isoformat() if published else "",
                "updated": "",
                "relevance": rel,
                "popularity": pop,
                "recency": rec,
                "final_score": final_score(rel, pop, rec),
            })

        start += page_size

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
