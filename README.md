# Discovery Dashboard

Find trending repos, models, datasets, and papers across your interests — automatically.

Edit one file with your topics, run one script, get a filterable dashboard in your browser.

---

## How to Use

### 1. Download

Click the green **Code** button above → **Download ZIP** → unzip the folder.

### 2. Pick your topics

Open `topics.toml` in any text editor (Notepad, TextEdit, VS Code — anything works). You'll see example topics like this:

```toml
[[topics]]
name = "AI/ML Tools"
keywords = [
    "RAG", "retrieval augmented generation", "vector database",
    "LangChain", "agent framework", "fine-tuning", "LoRA",
]
```

Change these to whatever you're interested in. Delete the examples, add your own. Each `[[topics]]` block becomes a tab in your dashboard. For example:

```toml
[[topics]]
name = "Robotics"
keywords = [
    "robot learning", "reinforcement learning", "sim-to-real",
    "manipulation", "navigation", "embodied AI",
]

[[topics]]
name = "Game Dev"
keywords = [
    "game engine", "procedural generation", "physics simulation",
    "Unreal Engine", "Unity", "Godot", "shader",
]
```

**Tips:**
- Use specific phrases like `"gaussian splatting"` not just `"3D"`
- 10-20 keywords per topic works well
- 3-6 topics is the sweet spot
- Add `negative_keywords = ["crypto", "stock"]` to filter out noise (optional)

### 3. Run it

**Windows:** Double-click `run.bat`

**Mac/Linux:** Double-click `run.sh` (or open Terminal and run `./run.sh`)

That's it. The script installs everything automatically and opens the dashboard in your browser.

> **Note:** You need Python installed. If you don't have it, the script will tell you where to get it — just go to [python.org/downloads](https://www.python.org/downloads/), click the big download button, and install it. On Windows, make sure to check **"Add Python to PATH"** during installation.

---

## What You Get

- **10 sources** searched automatically — GitHub, HuggingFace, HF Daily Papers, Semantic Scholar, Hacker News, Civitai, RSS feeds, arXiv, Dev.to, and Reddit
- **Smart scoring** — results ranked by keyword relevance, popularity (stars/downloads), and recency. Zero-relevance items are filtered out.
- **Filter by topic, time range, or source** — all instant, no reloading
- **Search** — full-text search across all results
- **Watchlist** — bookmark items, add notes and tags, export to file
- **Top Picks** — best items per topic at the top of the page

To update your results, just run the script again. It caches results for 1 hour so repeated runs are fast.

---

## Optional: API Keys

Everything works without API keys. But you can optionally add them for better results:

| Key | What it does | How to get it (free) |
|-----|-------------|---------------------|
| `GITHUB_TOKEN` | More GitHub results (raises rate limit from 60 to 5,000/hr) | [github.com/settings/tokens](https://github.com/settings/tokens) — click "Generate new token", no permissions needed |
| `REDDIT_CLIENT_ID` + `REDDIT_CLIENT_SECRET` | Enables the Reddit source | [reddit.com/prefs/apps](https://www.reddit.com/prefs/apps) — click "create app", select "script" |

To use them: copy `.env.example` to `.env` and fill in your keys.

---

## Sources

| Source | What it finds | On by default |
|--------|--------------|:---:|
| GitHub | Repos | Yes |
| HuggingFace | Models, datasets, spaces | Yes |
| HF Daily Papers | Curated ML papers | Yes |
| Semantic Scholar | Academic papers with citations | Yes |
| Hacker News | Tech discussions and links | Yes |
| Civitai | Stable Diffusion models, LoRAs | Yes |
| RSS Feeds | AI/ML blogs (OpenAI, Google, Anthropic, etc.) | Yes |
| arXiv | Research papers (high volume) | No |
| Dev.to | Developer articles | No |
| Reddit | Subreddit posts (needs API key) | No |

Toggle any source on/off using the checkboxes in the dashboard.

---

## Advanced

<details>
<summary>Command-line options</summary>

```bash
python dashboard.py              # fetch all, generate dashboard
python dashboard.py --no-cache   # force re-fetch everything
python dashboard.py --serve      # start local server with refresh button
python dashboard.py --port 8080  # custom server port
```

</details>

<details>
<summary>Refresh button</summary>

Run with `python dashboard.py --serve` to get a local server at `http://localhost:5111`. The dashboard will have a working Refresh button that fetches fresh data — usable once per day.

Without `--serve`, the refresh button won't work (it's a static HTML file). Just re-run the script instead.

</details>

<details>
<summary>Weekly digest</summary>

Generate a plain English summary of what's new:

```bash
python digest.py
```

Outputs to `data/digests/digest_YYYY-MM-DD.md`. To automate it weekly (Mac/Linux):

```bash
# Add to crontab — runs every Monday at 8am
0 8 * * 1 cd /path/to/discovery-dashboard && .venv/bin/python digest.py
```

</details>

<details>
<summary>Reddit subreddits</summary>

Add `subreddits` to any topic in `topics.toml`:

```toml
[[topics]]
name = "Game Dev"
keywords = ["game engine", "procedural generation"]
subreddits = ["gamedev", "indiegaming", "proceduralgeneration"]
```

Requires Reddit API keys (see API Keys section above).

</details>

<details>
<summary>How scoring works</summary>

Each result gets a score from three factors:

- **Relevance** — how many of your keywords match (title matches count 2x, diminishing returns via sqrt)
- **Popularity** — stars, downloads, likes, points (capped to prevent domination)
- **Recency** — bonus for items published in the last 6 months

Formula: `relevance × (1 + popularity + recency)`. Items with zero keyword relevance are filtered out entirely.

</details>

---

## License

MIT
