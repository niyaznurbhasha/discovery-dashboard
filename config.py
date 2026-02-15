"""Load user topics from topics.toml and provide defaults."""

import re
import sys
import tomllib
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Dict, List

TOPICS_FILE = Path(__file__).parent / "topics.toml"


@dataclass
class Topic:
    name: str
    slug: str
    positive_keywords: List[str]
    negative_keywords: List[str]
    search_queries: List[str]
    subreddits: List[str] = field(default_factory=list)


def _slugify(name: str) -> str:
    """Convert topic name to a URL-safe slug."""
    s = name.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def _load_topics() -> Dict[str, Topic]:
    """Load topics from topics.toml."""
    if not TOPICS_FILE.exists():
        print(f"Error: {TOPICS_FILE} not found.")
        print("Copy topics.toml.example or create topics.toml with your interests.")
        print("See README.md for details.")
        sys.exit(1)

    with open(TOPICS_FILE, "rb") as f:
        data = tomllib.load(f)

    topics_list = data.get("topics", [])
    if not topics_list:
        print("Error: No [[topics]] defined in topics.toml.")
        print("Add at least one topic with a name and keywords.")
        sys.exit(1)

    topics = {}
    for t in topics_list:
        name = t.get("name", "").strip()
        keywords = t.get("keywords", [])
        negative = t.get("negative_keywords", [])
        subreddits = t.get("subreddits", [])

        if not name:
            print(f"Warning: Skipping topic with missing name: {t}")
            continue

        # Keywords are optional — fall back to the topic name
        if not keywords:
            keywords = [name]

        slug = _slugify(name)
        # Use first 8 keywords as search queries (shorter, for API searches)
        search_queries = keywords[:8]

        topics[slug] = Topic(
            name=name,
            slug=slug,
            positive_keywords=keywords,
            negative_keywords=negative,
            search_queries=search_queries,
            subreddits=subreddits,
        )

    if not topics:
        print("Error: No valid topics found in topics.toml.")
        sys.exit(1)

    return topics


TOPICS = _load_topics()

# Time ranges
TIME_RANGES = {
    "today": timedelta(days=1),
    "week": timedelta(weeks=1),
    "month": timedelta(days=30),
    "3months": timedelta(days=90),
    "6months": timedelta(days=180),
    "year": timedelta(days=365),
    "all": None,
}

# Cache TTL (seconds)
DEFAULT_CACHE_TTL = 3600  # 1 hour

# API settings
GITHUB_TOKEN_ENV = "GITHUB_TOKEN"
REDDIT_CLIENT_ID_ENV = "REDDIT_CLIENT_ID"
REDDIT_CLIENT_SECRET_ENV = "REDDIT_CLIENT_SECRET"
REDDIT_USER_AGENT = "discovery_dashboard/1.0"

# Source defaults: which are ON out of the box
SOURCE_DEFAULTS = {
    "github": True,
    "huggingface": True,
    "hf_papers": True,
    "hacker_news": True,
    "rss_feeds": True,
    "civitai": True,
    "semantic_scholar": True,
    "arxiv": False,       # large volume — check to enable
    "devto": False,       # lower signal for ML
    "reddit": False,      # requires API credentials
}

# RSS feeds (curated AI/ML blogs)
RSS_FEEDS = [
    ("HuggingFace Blog", "https://huggingface.co/blog/feed.xml"),
    ("OpenAI Blog", "https://openai.com/blog/rss.xml"),
    ("Google AI Blog", "https://blog.google/technology/ai/rss/"),
    ("The Gradient", "https://thegradient.pub/rss/"),
    ("BAIR Blog", "https://bair.berkeley.edu/blog/feed.xml"),
    ("Towards Data Science", "https://towardsdatascience.com/feed"),
    ("Import AI", "https://importai.substack.com/feed"),
    ("Unwind AI", "https://unwindai.substack.com/feed"),
    ("Lilian Weng", "https://lilianweng.github.io/index.xml"),
    ("Anthropic", "https://www.anthropic.com/feed.xml"),
    ("DeepMind", "https://deepmind.google/blog/rss.xml"),
]

# Civitai period mapping
CIVITAI_PERIODS = {
    "today": "Day",
    "week": "Week",
    "month": "Month",
    "3months": "Month",
    "6months": "Year",
    "year": "Year",
    "all": "AllTime",
}
