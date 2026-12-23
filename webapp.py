"""Mood Garden - interactive local web dashboard.

Run this and your garden opens in the browser as a LIVE page you can log from
directly - pick a mood, tick habits, add a note, hit save, and the garden
updates. No Claude needed for this path (though the MCP server still works and
writes to the same database, so you can use either).

    python webapp.py          # serves http://127.0.0.1:8765 and opens it

Deliberately built on Python's standard-library http.server - zero extra
dependencies, so it runs anywhere Python does. For a bigger app you'd reach for
Flask/FastAPI, but for one page with one form, stdlib keeps it honest.
"""
from __future__ import annotations

import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import render
import store

HOST, PORT = "127.0.0.1", 8765

store.init_db()


def build_form() -> str:
    """The 'log today' form, prefilled if today is already logged (so it edits
    rather than duplicates)."""
    today_entry = store.get_day(date.today().isoformat())
    cur_mood = today_entry["mood"] if today_entry else 7
    cur_energy = today_entry["energy"] if today_entry and today_entry["energy"] else 6
    cur_note = (today_entry["note"] if today_entry else "") or ""
    done = set(h.lower() for h in (today_entry["habits"] if today_entry else []))

    # chips for every habit you've used before, pre-ticked if done today
    known = sorted({h for e in store.get_entries() for h in e["habits"]}, key=str.lower)
    if not known:
        known = ["water", "walk", "reading", "yoga", "journaling"]  # friendly starters
    chips = []
    for h in known:
        checked = " checked" if h.lower() in done else ""
        chips.append(
            f"<label class='habit-chip'><input type='checkbox' name='habit' "
            f"value='{render._esc(h)}'{checked}>{render._esc(h)}</label>"
        )
    chips_html = "".join(chips)

    verb = "Update today" if today_entry else "Log today"
    return (
        "<form class='logform' method='POST' action='/log'>"
        + f"<h2>{verb}</h2>"
        + "<div class='row2'>"
        + ("<div class='fg'><label>Mood</label><div class='slider-row'>"
           f"<input type='range' min='1' max='10' name='mood' value='{cur_mood}' "
           "oninput='this.nextElementSibling.value=this.value'>"
           f"<output>{cur_mood}</output></div></div>")
        + ("<div class='fg'><label>Energy</label><div class='slider-row'>"
           f"<input type='range' min='1' max='10' name='energy' value='{cur_energy}' "
           "oninput='this.nextElementSibling.value=this.value'>"
           f"<output>{cur_energy}</output></div></div>")
        + "</div>"
        + f"<div class='fg'><label>Habits done</label><div class='habits-wrap'>{chips_html}</div></div>"
        + "<div class='fg'><label>Add new habits (comma separated)</label>"
          "<input type='text' name='new_habits' placeholder='e.g. meditation, guitar'></div>"
        + f"<div class='fg'><label>Note</label><input type='text' name='note' "
          f"value='{render._esc(cur_note)}' placeholder='anything about today...'></div>"
        + "<button class='save' type='submit'>&#127793; Save day</button>"
        + "</form>"
    )


class Handler(BaseHTTPRequestHandler):
    def _send_html(self, html_text: str, status: int = 200) -> None:
        body = html_text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (stdlib naming)
        if self.path in ("/", "/index.html"):
            self._send_html(render.build_dashboard(top_html=build_form(), live=True))
        elif self.path == "/partial":
            # just the bits that change: the (refreshed) form + the viz.
            # The JS swaps this into #content for a no-reload update.
            self._send_html(build_form() + render.build_body())
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):  # noqa: N802
        if self.path != "/log":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", 0))
        data = parse_qs(self.rfile.read(length).decode("utf-8"))

        mood = int(data.get("mood", ["7"])[0])
        energy = int(data.get("energy", ["0"])[0]) or None
        note = (data.get("note", [""])[0] or "").strip() or None
        habits = list(data.get("habit", []))
        for chunk in data.get("new_habits", [""])[0].split(","):
            if chunk.strip():
                habits.append(chunk.strip())

        store.log_day(mood=mood, energy=energy, habits=habits, note=note)

        # If the browser's JS submitted this (fetch), it will pull /partial
        # itself - just acknowledge. Otherwise do Post/Redirect/Get so a
        # no-JS form submit still lands back on a fresh page.
        if self.headers.get("X-Requested-With") == "fetch":
            self.send_response(204)  # No Content
            self.end_headers()
        else:
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

    def log_message(self, *args):  # silence per-request console noise
        pass


def main():
    url = f"http://{HOST}:{PORT}/"
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Mood Garden is live at {url}  (Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Your garden data is saved.")
        server.shutdown()


if __name__ == "__main__":
    main()
