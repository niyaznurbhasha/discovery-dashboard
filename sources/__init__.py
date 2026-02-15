"""Source modules for the discovery dashboard."""

from sources import (
    arxiv_papers,
    civitai,
    devto,
    github,
    hacker_news,
    hf_papers,
    huggingface,
    reddit,
    rss_feeds,
    semantic_scholar,
)

ALL_SOURCES = {
    "github": github,
    "huggingface": huggingface,
    "hf_papers": hf_papers,
    "hacker_news": hacker_news,
    "reddit": reddit,
    "civitai": civitai,
    "devto": devto,
    "rss_feeds": rss_feeds,
    "arxiv": arxiv_papers,
    "semantic_scholar": semantic_scholar,
}
