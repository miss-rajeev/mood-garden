"""Mood Garden - local storage layer.

One SQLite file, no external dependencies. Each row is one day you logged:
a mood score, an energy score, the habits you did, and an optional note.

Everything the MCP server knows about your history goes through here, so
this file has no idea Claude or MCP exist - it's just a tiny data store you
could reuse anywhere. (Separating "store my data" from "expose tools to
Claude" is a habit worth keeping: it keeps each file easy to reason about.)
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

# The database lives next to this file, so it doesn't matter what directory
# the server is launched from.
DB_PATH = Path(__file__).resolve().parent / "mood_garden.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["mood"]
    return conn


def init_db() -> None:
    """Create the table if it doesn't exist yet. Safe to call every startup."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                day        TEXT PRIMARY KEY,   -- 'YYYY-MM-DD', one row per day
                mood       INTEGER NOT NULL,   -- 1..10
                energy     INTEGER,            -- 1..10, optional
                habits     TEXT NOT NULL,      -- JSON list of habit names done
                note       TEXT,               -- free text, optional
                updated_at TEXT NOT NULL       -- ISO timestamp of last write
            )
            """
        )


def _today() -> str:
    return date.today().isoformat()


def log_day(
    mood: int,
    energy: int | None = None,
    habits: list[str] | None = None,
    note: str | None = None,
    day: str | None = None,
) -> dict:
    """Insert or update one day's entry. Re-logging the same day overwrites it
    (so "actually my mood was a 6" just works). Returns the saved row."""
    day = day or _today()
    mood = max(1, min(10, int(mood)))  # clamp into 1..10 so bad input can't poison the viz
    if energy is not None:
        energy = max(1, min(10, int(energy)))
    # normalise habit names: strip, drop blanks, de-dupe, keep order
    clean_habits: list[str] = []
    for h in habits or []:
        h = str(h).strip()
        if h and h.lower() not in [x.lower() for x in clean_habits]:
            clean_habits.append(h)

    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO entries (day, mood, energy, habits, note, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(day) DO UPDATE SET
                mood=excluded.mood,
                energy=excluded.energy,
                habits=excluded.habits,
                note=excluded.note,
                updated_at=excluded.updated_at
            """,
            (day, mood, energy, json.dumps(clean_habits), note, datetime.now().isoformat(timespec="seconds")),
        )
    return get_day(day)


def get_day(day: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM entries WHERE day = ?", (day,)).fetchone()
    return _row_to_dict(row) if row else None


def get_entries(days: int | None = None) -> list[dict]:
    """Return entries newest-first. If `days` is given, only the last N calendar
    days (by date, not by row count)."""
    with _connect() as conn:
        if days:
            cutoff = (date.today() - timedelta(days=days - 1)).isoformat()
            rows = conn.execute(
                "SELECT * FROM entries WHERE day >= ? ORDER BY day DESC", (cutoff,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM entries ORDER BY day DESC").fetchall()
    return [_row_to_dict(r) for r in rows]


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "day": row["day"],
        "mood": row["mood"],
        "energy": row["energy"],
        "habits": json.loads(row["habits"]),
        "note": row["note"],
        "updated_at": row["updated_at"],
    }


# ---- small analytics helpers (used by the dashboard and the vibe_check tool) ----

def logging_streak() -> int:
    """How many consecutive days up to today have an entry."""
    entries = {e["day"] for e in get_entries()}
    streak = 0
    d = date.today()
    while d.isoformat() in entries:
        streak += 1
        d -= timedelta(days=1)
    return streak


def habit_streaks() -> dict[str, int]:
    """Current consecutive-day streak for each habit ever logged."""
    entries = {e["day"]: set(h.lower() for h in e["habits"]) for e in get_entries()}
    all_habits = sorted({h for hs in entries.values() for h in hs})
    out: dict[str, int] = {}
    for habit in all_habits:
        streak = 0
        d = date.today()
        while habit in entries.get(d.isoformat(), set()):
            streak += 1
            d -= timedelta(days=1)
        out[habit] = streak
    return out


def avg_mood(days: int) -> float | None:
    moods = [e["mood"] for e in get_entries(days)]
    return round(sum(moods) / len(moods), 1) if moods else None
