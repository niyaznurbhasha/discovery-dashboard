"""Keyword scoring and relevance computation."""

import math
import re
from datetime import datetime, timezone
from functools import lru_cache
from typing import List, Optional


@lru_cache(maxsize=4096)
def _compile_pattern(keyword: str) -> re.Pattern:
    """Compile a word-boundary regex for a keyword (cached)."""
    return re.compile(r'\b' + re.escape(keyword.lower()) + r'\b')


def _count_matches(text: str, keywords: List[str]) -> int:
    """Count how many keywords match with word boundaries."""
    t = (text or "").lower()
    return sum(1 for k in keywords if _compile_pattern(k).search(t))


def keyword_score(
    title: str,
    description: str,
    positive: List[str],
    negative: List[str],
) -> float:
    """Score by keyword matches with word boundaries, title weighted 2x, sqrt diminishing returns.

    Changes from v1:
      A. Word-boundary matching (regex \\b) — "fitness" won't match "overfitting"
      B. Title counts 2x — keyword in title is a stronger signal
      D. sqrt diminishing returns — 16 matches → 4 points, not 16
    """
    pos_title = _count_matches(title, positive)
    pos_desc = _count_matches(description, positive)
    neg_title = _count_matches(title, negative)
    neg_desc = _count_matches(description, negative)

    # Title matches count double
    raw_pos = pos_title * 2 + pos_desc
    raw_neg = neg_title * 2 + neg_desc

    # Diminishing returns via sqrt (cap at reasonable level)
    pos_score = math.sqrt(max(0, raw_pos))
    neg_score = math.sqrt(max(0, raw_neg))

    return pos_score - 1.5 * neg_score


def popularity_score(
    downloads: int = 0,
    stars: int = 0,
    likes: int = 0,
    score_points: int = 0,
    comments: int = 0,
    rating: float = 0.0,
    rating_count: int = 0,
) -> float:
    """Compute popularity from available metrics (capped to prevent domination)."""
    d = max(0, downloads)
    s = max(0, stars)
    lk = max(0, likes)
    pts = max(0, score_points)
    cmt = max(0, comments)

    total = 0.0
    total += min(6.0, math.sqrt(d) / 500.0)     # downloads
    total += min(4.0, math.sqrt(s) / 50.0)       # stars
    total += min(3.0, lk / 500.0)                # likes
    total += min(3.0, math.sqrt(pts) / 30.0)     # points (HN, Reddit)
    total += min(2.0, math.sqrt(cmt) / 20.0)     # comments
    if rating > 0 and rating_count > 0:
        total += min(2.0, (rating / 5.0) * min(1.0, rating_count / 100.0) * 2.0)
    return total


def recency_bonus(dt: Optional[datetime]) -> float:
    """Linear decay over 6 months. Recent items get up to 6 bonus points."""
    if not dt:
        return 0.0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    age_days = (datetime.now(timezone.utc) - dt).total_seconds() / 86400
    return max(0.0, 6.0 - min(6.0, age_days / 30.0))


def final_score(relevance: float, popularity: float, recency: float) -> float:
    """Multiplicative scoring: relevance gates everything.

    Change C: relevance × (1 + popularity + recency)
    Zero relevance = zero score, no matter how popular.
    """
    if relevance <= 0:
        return 0.0
    return relevance * (1.0 + popularity + recency)
