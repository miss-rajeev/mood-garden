# 🌱 Mood Garden

A habit & mood tracker you **talk to** — and that grows a garden.

![Mood Garden dashboard](screenshot.png)

Mood Garden is a custom [MCP (Model Context Protocol)](https://modelcontextprotocol.io)
server. Instead of opening an app and tapping boxes, you just tell Claude how
your day went:

> "log my day — mood's about a 7, did yoga, reading and journaling, bit tired"

Claude calls the server's tools to record it. Ask to **"show my garden"** and it
generates a self-contained visual dashboard and opens it in your browser:

- 🌻 **a growing garden** — one plant per day; more habits = a taller, leafier
  plant; 3+ habits blooms a flower colored by that day's mood; the sky is tinted
  by your recent average mood
- 📅 **a mood heatmap** — GitHub-contributions style, colored by mood
- 🔥 **habit streaks** — how many days in a row you've kept each habit
- 📊 **stat tiles** — logging streak, 7-day average mood (with trend), and more

Prefer clicking to talking? There's also an **interactive local web dashboard**
(`python webapp.py`) — the same visuals plus a form to log mood/habits/note right
on the page. Both ways write to the same database, so use whichever you feel like.

Everything runs locally. Your data lives in a single SQLite file; the dashboard
is one standalone HTML file with no external dependencies.

## How it's built

| File | Role |
|------|------|
| `server.py` | The MCP server. Each `@mcp.tool()` function becomes a tool Claude can call. The docstrings + type hints *are* the tool's interface. |
| `store.py`  | Storage + analytics (SQLite, standard library only). Knows nothing about MCP. |
| `render.py` | Builds the visual dashboard (inline CSS + SVG). |
| `webapp.py` | Interactive local web dashboard (stdlib `http.server`) with a log form. |
| `seed_demo.py` | Fills ~2 weeks of example data for a demo/screenshot. |

The tools exposed to Claude:

- `log_day(mood, habits, energy, note, day)` — record/update a day
- `show_garden()` — generate + open the dashboard
- `vibe_check(days)` — a quick written summary of your recent trend
- `get_history(days)` — raw entries, so Claude can reason ("which habit lifts my mood most?")

## Setup

```bash
# 1. Create the environment and install the MCP SDK
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install "mcp[cli]<2"

# 2. (optional) populate demo data so the garden looks alive
.venv/Scripts/python.exe seed_demo.py

# 3. Register the server with Claude Code (one time, available everywhere)
claude mcp add -s user mood-garden -- "<full-path>/.venv/Scripts/python.exe" "<full-path>/server.py"
```

Then restart Claude Code and just talk to it: *"log my day…"*, *"show my garden"*,
*"how have I been doing this week?"*

### Or use the web dashboard (no Claude needed)

```bash
.venv/Scripts/python.exe webapp.py   # opens http://127.0.0.1:8765
```

On Windows you can just **double-click `start_garden.bat`** instead.

Pick a mood, tick habits, add a note, hit **Save** — the garden updates live,
with no page reload. Ctrl+C in the terminal (or close the window) to stop the
server.

> Works with any MCP client, not just Claude Code — e.g. Claude Desktop — since
> it speaks the standard protocol over stdio.

## Why I built it

A fun way to learn the Model Context Protocol end to end: defining tools, the
schema Claude reads, local persistence, and generating a shareable visualization
— wrapped around something I'd actually use every day.
