"""Populate the garden with ~2 weeks of example data, so the dashboard looks
alive for a demo or screenshot. Safe to re-run (it overwrites those days).

    python seed_demo.py

Want a clean slate for real use afterwards? Just delete mood_garden.db.
"""
from datetime import date, timedelta

import store

store.init_db()

# (days_ago, mood, energy, habits, note)
DEMO = [
    (13, 5, 4, ["water"], "slow start to the fortnight"),
    (12, 6, 5, ["water", "walk"], ""),
    (11, 4, 3, [], "rough day, skipped everything"),
    (10, 6, 6, ["water", "reading"], ""),
    (9, 7, 6, ["water", "walk", "reading"], "found a rhythm"),
    (8, 7, 7, ["water", "yoga", "reading"], ""),
    (7, 8, 7, ["water", "yoga", "reading", "journaling"], "great deep-work day"),
    (6, 6, 5, ["water", "walk"], ""),
    (5, 7, 6, ["water", "reading", "journaling"], ""),
    (4, 8, 8, ["water", "yoga", "reading", "journaling"], "interview prep went well"),
    (3, 9, 8, ["water", "yoga", "reading", "journaling", "walk"], "best day in a while"),
    (2, 7, 6, ["water", "reading"], ""),
    (1, 8, 7, ["water", "yoga", "journaling"], ""),
    (0, 8, 7, ["water", "reading", "journaling"], "shipped a fun project"),
]

for days_ago, mood, energy, habits, note in DEMO:
    day = (date.today() - timedelta(days=days_ago)).isoformat()
    store.log_day(mood=mood, energy=energy, habits=habits, note=note or None, day=day)

print(f"Seeded {len(DEMO)} days of demo data into {store.DB_PATH}")
