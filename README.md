# Discovery Dashboard

A personal discovery engine that finds trending repos, models, datasets, and papers across your interests. Edit one config file, run one command, and get a filterable HTML dashboard.

![Dashboard Preview](docs/preview.png)

## Quick Start

**1. Clone and install:**

```bash
git clone https://github.com/YOUR_USERNAME/discovery-dashboard.git
cd discovery-dashboard
pip install -r requirements.txt
```

**2. Pick your topics** — open `topics.toml` and edit it:

```toml
[[topics]]
name = "Robotics"
keywords = [
    "robot learning", "reinforcement learning", "sim-to-real",
    "manipulation", "navigation", "embodied AI",
]
```

That's it. Add as many `[[topics]]` blocks as you want (3-6 is the sweet spot).

**3. Run it:**

```bash
python dashboard.py
```

Open `output/dashboard.html` in your browser.

## What You Get

- **10 sources** searched automatically: GitHub, HuggingFace (models/datasets/spaces), HF Daily Papers, Semantic Scholar, Hacker News, Civitai, Dev.to, RSS feeds (AI blogs), arXiv, and Reddit
- **Smart scoring** — results ranked by keyword relevance, popularity (stars/downloads), and recency
- **Filter by topic, time range, or source** — all client-side, instant
- **Watchlist** — bookmark items, add notes and tags, export as JSONL
- **Weekly digest** — auto-generated plain English summary of what's new
- **Refresh button** — fetch fresh data once per day from the dashboard itself

## Topics Config

The file `topics.toml` controls what the dashboard searches for. Each topic becomes a tab.

```toml
[[topics]]
name = "My Topic"                  # displayed as a tab
keywords = ["keyword1", "keyword2"]  # what to search for
negative_keywords = ["noise1"]       # optional: filter these out
subreddits = ["relevant_sub"]        # optional: specific subreddits
```

**Tips:**
- Use specific phrases like `"gaussian splatting"` not just `"3D"`
- More keywords = more results. 10-20 keywords per topic works well.
- Add `negative_keywords` to filter out noise (e.g., `"crypto"` if you're tracking finance ML)

## Optional: API Keys

The dashboard works without any API keys. But you can optionally add them for better results:

| Key | What it does | How to get it |
|-----|-------------|---------------|
| `GITHUB_TOKEN` | Raises GitHub rate limit from 60 to 5,000 requests/hour | [github.com/settings/tokens](https://github.com/settings/tokens) (no permissions needed) |
| `REDDIT_CLIENT_ID` + `REDDIT_CLIENT_SECRET` | Enables the Reddit source | [reddit.com/prefs/apps](https://www.reddit.com/prefs/apps) (select "script") |

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
```

## Refresh Button

When you run the dashboard with `--serve`, you get a local server with a refresh button:

```bash
python dashboard.py --serve
```

Then open `http://localhost:5111`. The refresh button fetches fresh data from all sources — you can use it once per day.

Without `--serve`, just re-run `python dashboard.py` whenever you want fresh data.

## Weekly Digest

Generate a plain English summary of what's new:

```bash
python digest.py
```

Outputs to `data/digests/digest_YYYY-MM-DD.md`. Set up a cron job to run it weekly:

```bash
# Every Monday at 8am
0 8 * * 1 cd /path/to/discovery-dashboard && python digest.py
```

## Sources

| Source | What it finds | Default |
|--------|--------------|---------|
| GitHub | Trending repos | ON |
| HuggingFace | Models, datasets, spaces | ON |
| HF Daily Papers | Curated ML papers | ON |
| Semantic Scholar | Academic papers with citation data | ON |
| Hacker News | Tech discussions | ON |
| Civitai | Stable Diffusion models, LoRAs | ON |
| RSS Feeds | AI/ML blog posts (OpenAI, Google AI, Anthropic, etc.) | ON |
| arXiv | Research papers (large volume) | OFF |
| Dev.to | Developer articles | OFF |
| Reddit | Subreddit posts (requires API key) | OFF |

Toggle sources on/off using the checkboxes in the dashboard.

## How Scoring Works

Each result gets a score based on three factors:

- **Relevance** — how many of your keywords match (title matches count 2x)
- **Popularity** — stars, downloads, likes, points (with diminishing returns)
- **Recency** — bonus for items published in the last 6 months

The formula is multiplicative: `relevance x (1 + popularity + recency)`. Items with zero keyword relevance are filtered out entirely, so you only see things that match your interests.

## Project Structure

```
discovery-dashboard/
├── topics.toml          # YOUR config — edit this
├── dashboard.py         # main entry point
├── sources/             # one module per data source
├── scoring.py           # relevance + popularity + recency scoring
├── cache.py             # local JSON cache (1-hour TTL)
├── render.py            # HTML dashboard generator
├── digest.py            # weekly digest generator
├── output/
│   └── dashboard.html   # generated dashboard (open in browser)
└── cache/               # auto-generated, gitignored
```

## License

MIT
