r"""Mood Garden - the MCP server.

This is the whole point of the project: it exposes a handful of tools over the
Model Context Protocol so you can just *talk* to Claude ("log my day, mood 7,
did yoga and journaling") and Claude calls these functions for you.

How MCP works here, in three lines:
  1. We make a FastMCP server and decorate plain Python functions with @mcp.tool().
  2. FastMCP reads each function's name, type hints, and docstring to build the
     tool schema Claude sees - so clear docstrings are not optional, they're how
     Claude knows when to call the tool.
  3. `mcp.run()` speaks the protocol over stdin/stdout; Claude launches this
     script as a subprocess and talks to it.

Run it yourself for a sanity check:  python server.py   (it'll wait on stdin)
Register it with Claude Code (one time):
  claude mcp add mood-garden -- "<path>\.venv\Scripts\python.exe" "<path>\server.py"
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

import render
import store

# Make sure the database exists before any tool runs.
store.init_db()

mcp = FastMCP("mood-garden")


@mcp.tool()
def log_day(
    mood: int,
    habits: list[str] | None = None,
    energy: int | None = None,
    note: str | None = None,
    day: str | None = None,
) -> str:
    """Log (or update) how a day went in the user's Mood Garden.

    Call this whenever the user describes their day, mood, energy, or habits.

    Args:
        mood: Overall mood, 1 (rough) to 10 (great). Required.
        habits: Habits the user did that day, e.g. ["yoga", "reading", "water"].
            Free-form names; reuse the user's wording so streaks line up.
        energy: Optional energy level, 1 to 10.
        note: Optional short free-text note about the day.
        day: Optional date as 'YYYY-MM-DD'. Omit for today. Use this only if the
            user is logging a past day on purpose.

    Returns a short confirmation describing what was saved.
    """
    saved = store.log_day(mood=mood, energy=energy, habits=habits, note=note, day=day)
    streak = store.logging_streak()
    hb = ", ".join(saved["habits"]) if saved["habits"] else "no habits"
    return (
        f"Logged {saved['day']}: mood {saved['mood']}/10"
        + (f", energy {saved['energy']}/10" if saved["energy"] else "")
        + f", {hb}. Logging streak: {streak} day(s). "
        "Say 'show my garden' to see it grow."
    )


@mcp.tool()
def show_garden() -> str:
    """Generate the visual Mood Garden dashboard (mood heatmap, habit streaks,
    and the growing-garden picture) and open it in the user's web browser.
    Call this when the user asks to see their garden, dashboard, stats, or
    progress. Returns the path to the generated HTML file."""
    path = render.write_and_open(open_browser=True)
    return f"Opened your Mood Garden dashboard in the browser ({path})."


@mcp.tool()
def vibe_check(days: int = 7) -> str:
    """Summarize the user's recent trend in words (no browser needed). Good for
    a quick check-in or when the user asks 'how have I been doing?'.

    Args:
        days: How many recent days to summarize (default 7).
    """
    entries = store.get_entries(days)
    if not entries:
        return "No entries yet. Log a day first with something like 'mood 7, did a walk'."
    avg = store.avg_mood(days)
    streak = store.logging_streak()
    habit_streaks = store.habit_streaks()
    hot = [h for h, v in sorted(habit_streaks.items(), key=lambda kv: -kv[1]) if v >= 2][:3]
    best = store.avg_mood(days)
    moods = [e["mood"] for e in entries]
    hi, lo = max(moods), min(moods)
    parts = [
        f"Over the last {len(entries)} logged day(s): average mood {avg}/10 "
        f"(ranged {lo}-{hi}).",
        f"You're on a {streak}-day logging streak.",
    ]
    if hot:
        parts.append("Habits on a roll: " + ", ".join(f"{h} ({habit_streaks[h]}d)" for h in hot) + ".")
    return " ".join(parts)


@mcp.tool()
def get_history(days: int | None = None) -> list[dict]:
    """Return the raw logged entries (newest first) so Claude can reason over
    them - e.g. to answer 'which habit helps my mood most?'. Each entry has
    day, mood, energy, habits, note.

    Args:
        days: Optional. Limit to the last N days. Omit for all history.
    """
    return store.get_entries(days)


if __name__ == "__main__":
    mcp.run()  # speaks MCP over stdio; Claude launches this and connects
