"""RSS feeds from AI newsletters and blogs."""

import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import List

import feedparser

from config import RSS_FEEDS, Topic
from scoring import final_score, keyword_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "RSS"
SOURCE_KEY = "rss_feeds"

# Flat popularity for curated sources (no metrics available)
CURATED_POPULARITY = 2.0


def _parse_date(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        tp = getattr(entry, key, None) or entry.get(key)
        if tp:
            try:
                import time as _time
                ts = _time.mktime(tp)
                return datetime.fromtimestamp(ts, tz=timezone.utc)
            except Exception:
                pass
    for key in ("published", "updated"):
        raw = entry.get(key, "")
        if raw:
            try:
                return parsedate_to_datetime(raw).astimezone(timezone.utc)
            except Exception:
                try:
                    return datetime.fromisoformat(raw.replace("Z", "+00:00"))
                except Exception:
                    pass
    return None


def fetch(topic: Topic, max_results: int = 50) -> List[dict]:
    """Fetch and score RSS feed entries against topic keywords."""
    results = []

    for feed_name, feed_url in RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_url)
        except Exception as e:
            log.warning("RSS feed %s failed: %s", feed_name, e)
            continue

        for entry in feed.entries[:30]:
            title = entry.get("title") or ""
            summary = entry.get("summary") or entry.get("description") or ""
            link = entry.get("link") or ""
            published = _parse_date(entry)

            rel = keyword_score(title, summary, topic.positive_keywords, topic.negative_keywords)
            if rel <= 0:
                continue

            pop = CURATED_POPULARITY  # flat — no popularity signal
            rec = recency_bonus(published)

            results.append({
                "title": f"{title[:180]} [{feed_name}]",
                "description": summary[:300],
                "url": link,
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
                "curated": True,
            })

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
