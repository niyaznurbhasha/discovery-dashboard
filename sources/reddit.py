"""Reddit subreddit posts via PRAW."""

import logging
import os
from datetime import datetime, timezone
from typing import List

from config import REDDIT_CLIENT_ID_ENV, REDDIT_CLIENT_SECRET_ENV, REDDIT_USER_AGENT, Topic
from scoring import final_score, keyword_score, popularity_score, recency_bonus

log = logging.getLogger(__name__)

SOURCE_NAME = "Reddit"
SOURCE_KEY = "reddit"


def fetch(topic: Topic, max_results: int = 60) -> List[dict]:
    """Search Reddit for posts in topic-relevant subreddits."""
    client_id = os.environ.get(REDDIT_CLIENT_ID_ENV)
    client_secret = os.environ.get(REDDIT_CLIENT_SECRET_ENV)
    if not client_id or not client_secret:
        log.info("Reddit credentials not set (%s, %s) — skipping", REDDIT_CLIENT_ID_ENV, REDDIT_CLIENT_SECRET_ENV)
        return []

    try:
        import praw
    except ImportError:
        log.warning("praw not installed — skipping Reddit")
        return []

    try:
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=REDDIT_USER_AGENT,
        )
    except Exception as e:
        log.warning("Reddit auth failed: %s", e)
        return []

    results = []
    seen = set()
    subreddits = topic.subreddits or []
    if not subreddits:
        return []

    multi = "+".join(subreddits)
    try:
        subreddit = reddit.subreddit(multi)
        posts = subreddit.hot(limit=100)
    except Exception as e:
        log.warning("Reddit fetch failed for %s: %s", multi, e)
        return []

    for post in posts:
        pid = post.id
        if pid in seen:
            continue
        seen.add(pid)

        title = post.title or ""
        selftext = (post.selftext or "")[:500]
        score_pts = int(getattr(post, "score", 0) or 0)
        comments = int(getattr(post, "num_comments", 0) or 0)

        created = None
        ts = getattr(post, "created_utc", None)
        if ts:
            created = datetime.fromtimestamp(float(ts), tz=timezone.utc)

        url = f"https://reddit.com{post.permalink}" if hasattr(post, "permalink") else ""

        rel = keyword_score(title, selftext, topic.positive_keywords, topic.negative_keywords)
        if rel <= 0:
            continue

        pop = popularity_score(score_points=score_pts, comments=comments)
        rec = recency_bonus(created)

        results.append({
            "title": title[:200],
            "description": selftext[:300],
            "url": url,
            "source": SOURCE_NAME,
            "source_key": SOURCE_KEY,
            "stars": 0,
            "forks": 0,
            "downloads": 0,
            "likes": 0,
            "comments": comments,
            "score_points": score_pts,
            "created": created.isoformat() if created else "",
            "updated": "",
            "relevance": rel,
            "popularity": pop,
            "recency": rec,
            "final_score": final_score(rel, pop, rec),
        })

    results.sort(key=lambda r: r["final_score"], reverse=True)
    return results[:max_results]
