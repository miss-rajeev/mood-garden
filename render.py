"""Mood Garden - dashboard renderer.

Turns your logged days into a single self-contained HTML file (inline CSS +
SVG, no internet, no libraries) and opens it in your browser. Self-contained
on purpose: you can email it, drop it in a portfolio, or screenshot it for a
demo GIF without anything else needing to be running.

The look is deliberately split into small build_* helpers so you can mess with
any one piece (colors, the plants, the layout) without untangling the rest -
good practice to copy when you build your own visual tools.
"""
from __future__ import annotations

import html
import webbrowser
from datetime import date, timedelta
from pathlib import Path

import store

OUT_PATH = Path(__file__).resolve().parent / "garden.html"

# A 10-step green ramp: mood 1 -> muted, mood 10 -> lush. Garden logic: every
# day is still growth, even a low one, so nothing is ugly-colored.
MOOD_RAMP = [
    "#3a444f", "#3c5a43", "#3f6b43", "#458349", "#4e9a51",
    "#57b25a", "#63c766", "#72d875", "#86e889", "#9df59f",
]


def mood_color(mood: int | None) -> str:
    if not mood:
        return "#1b212b"  # "no entry" cell
    return MOOD_RAMP[max(1, min(10, mood)) - 1]


def _esc(s: str | None) -> str:
    return html.escape(s) if s else ""


# ---------------------------------------------------------------- stat tiles
def build_tiles() -> str:
    streak = store.logging_streak()
    avg7 = store.avg_mood(7)
    avg_prev = store.avg_mood(14)
    total = len(store.get_entries())
    habit_streaks = store.habit_streaks()
    best_habit, best_val = ("-", 0)
    if habit_streaks:
        best_habit, best_val = max(habit_streaks.items(), key=lambda kv: kv[1])

    # trend arrow: this-week avg vs the fuller 14-day avg
    trend = ""
    if avg7 is not None and avg_prev is not None:
        if avg7 > avg_prev + 0.1:
            trend = "<span class='up'>&#9650;</span>"
        elif avg7 < avg_prev - 0.1:
            trend = "<span class='down'>&#9660;</span>"
        else:
            trend = "<span class='flat'>&#9644;</span>"

    tiles = [
        ("Logging streak", f"{streak}<span class='unit'> days</span>", "&#128293;"),
        ("Avg mood (7d)", (f"{avg7}{trend}" if avg7 is not None else "&mdash;"), "&#128522;"),
        ("Days in the garden", str(total), "&#127793;"),
        ("Best habit streak", f"{best_val}<span class='unit'> &times; {_esc(best_habit)}</span>", "&#127942;"),
    ]
    cells = "".join(
        f"<div class='tile'><div class='tile-ico'>{ico}</div>"
        f"<div class='tile-val'>{val}</div>"
        f"<div class='tile-label'>{label}</div></div>"
        for (label, val, ico) in tiles
    )
    return f"<section class='tiles'>{cells}</section>"


# ------------------------------------------------------------- mood heatmap
def build_heatmap(weeks: int = 14) -> str:
    entries = {e["day"]: e for e in store.get_entries()}
    today = date.today()
    # align the grid so the last column ends today, columns are weeks (Mon-start)
    start = today - timedelta(days=weeks * 7 - 1)
    start -= timedelta(days=start.weekday())  # back up to a Monday

    size, gap = 14, 4
    cols = ((today - start).days // 7) + 1
    width = cols * (size + gap)
    height = 7 * (size + gap)

    rects = []
    d = start
    while d <= today:
        idx = (d - start).days
        col, row = idx // 7, idx % 7
        x, y = col * (size + gap), row * (size + gap)
        e = entries.get(d.isoformat())
        fill = mood_color(e["mood"] if e else None)
        tip = f"{d.isoformat()}: mood {e['mood']}" if e else f"{d.isoformat()}: no entry"
        rects.append(
            f"<rect x='{x}' y='{y}' width='{size}' height='{size}' rx='3' "
            f"fill='{fill}'><title>{tip}</title></rect>"
        )
        d += timedelta(days=1)

    legend = "".join(
        f"<rect x='{i*16}' y='0' width='12' height='12' rx='2' fill='{MOOD_RAMP[i]}'></rect>"
        for i in range(0, 10, 2)
    )
    return (
        "<section class='panel'><h2>Mood over time</h2>"
        f"<svg class='heat' viewBox='0 0 {width} {height}' width='100%' "
        f"preserveAspectRatio='xMinYMin meet'>{''.join(rects)}</svg>"
        "<div class='heat-legend'><span>low</span>"
        f"<svg width='88' height='12'>{legend}</svg><span>high</span></div>"
        "</section>"
    )


# ------------------------------------------------------------ habit streaks
def build_habits() -> str:
    streaks = store.habit_streaks()
    if not streaks:
        return "<section class='panel'><h2>Habits</h2><p class='empty'>No habits logged yet - try \"log my day, did yoga and reading\".</p></section>"
    maxv = max(max(streaks.values()), 1)
    rows = []
    for habit, v in sorted(streaks.items(), key=lambda kv: -kv[1]):
        pct = int(100 * v / maxv)
        fire = " &#128293;" if v >= 3 else ""
        rows.append(
            f"<div class='habit'><div class='habit-name'>{_esc(habit)}</div>"
            f"<div class='bar'><div class='bar-fill' style='width:{pct}%'></div></div>"
            f"<div class='habit-val'>{v}d{fire}</div></div>"
        )
    return f"<section class='panel'><h2>Habit streaks</h2>{''.join(rows)}</section>"


# ------------------------------------------------------------------- garden
def build_garden(days: int = 14) -> str:
    """The signature visual: one plant per recent day. More habits that day =
    taller, leafier plant; 3+ habits blooms a flower colored by that day's mood.
    The sky is tinted by your recent average mood."""
    entries = {e["day"]: e for e in store.get_entries()}
    today = date.today()
    span = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]

    avg = store.avg_mood(days) or 5
    # sky: higher mood -> warmer, brighter dusk; lower -> cool, dim
    sky_top = mood_color(round(avg))
    sky_bot = "#0f1722" if avg < 5 else "#17202b"

    W, H = 1000, 320
    soil_y = H - 56
    cell = W / days
    plants = []
    for i, d in enumerate(span):
        cx = int(cell * i + cell / 2)
        e = entries.get(d.isoformat())
        n_habits = len(e["habits"]) if e else 0
        mood = e["mood"] if e else None
        plants.append(_plant_svg(cx, soil_y, n_habits, mood, bool(e)))

    return (
        "<section class='panel garden-panel'><h2>Your garden "
        f"<span class='sub'>last {days} days</span></h2>"
        f"<svg class='garden' viewBox='0 0 {W} {H}' width='100%'>"
        "<defs><linearGradient id='sky' x1='0' y1='0' x2='0' y2='1'>"
        f"<stop offset='0' stop-color='{sky_top}' stop-opacity='0.55'/>"
        f"<stop offset='1' stop-color='{sky_bot}'/></linearGradient></defs>"
        f"<rect x='0' y='0' width='{W}' height='{H}' fill='url(#sky)'/>"
        f"<rect x='0' y='{soil_y}' width='{W}' height='{H-soil_y}' fill='#3a2a1d'/>"
        f"<rect x='0' y='{soil_y}' width='{W}' height='6' fill='#4a3826'/>"
        f"{''.join(plants)}</svg></section>"
    )


def _plant_svg(cx: int, ground_y: int, n_habits: int, mood: int | None, has_entry: bool) -> str:
    """Draw one stylized plant. Growth stage derives from habit count."""
    if not has_entry:
        # a bare mound of soil for days you didn't log
        return f"<ellipse cx='{cx}' cy='{ground_y+2}' rx='10' ry='4' fill='#2e2013'/>"

    stage = 0 if n_habits == 0 else (1 if n_habits == 1 else (2 if n_habits == 2 else 3))
    stem_h = [14, 46, 84, 120][stage]
    top_y = ground_y - stem_h
    parts = [f"<ellipse cx='{cx}' cy='{ground_y+2}' rx='12' ry='4' fill='#2e2013'/>"]

    if stage == 0:
        # a sprout: two tiny leaves
        parts.append(f"<path d='M{cx} {ground_y} q-10 -8 -16 -2 q10 2 16 2' fill='#5bbf63'/>")
        parts.append(f"<path d='M{cx} {ground_y} q10 -8 16 -2 q-10 2 -16 2' fill='#5bbf63'/>")
        return f"<g>{''.join(parts)}</g>"

    parts.append(f"<rect x='{cx-3}' y='{top_y}' width='6' height='{stem_h}' rx='3' fill='#3f8f47'/>")
    # leaves up the stem
    for j in range(1, stage + 1):
        ly = ground_y - int(stem_h * j / (stage + 1))
        side = -1 if j % 2 else 1
        parts.append(
            f"<path d='M{cx} {ly} q{18*side} -10 {30*side} -2 q{-14*side} 10 {-30*side} 2' fill='#4ca356'/>"
        )
    if stage == 3:
        # a flower, petals colored by mood
        petal = mood_color(mood)
        for ang in range(0, 360, 60):
            import math
            px = cx + int(16 * math.cos(math.radians(ang)))
            py = top_y + int(16 * math.sin(math.radians(ang)))
            parts.append(f"<circle cx='{px}' cy='{py}' r='10' fill='{petal}'/>")
        parts.append(f"<circle cx='{cx}' cy='{top_y}' r='9' fill='#ffd54a'/>")
    return f"<g>{''.join(parts)}</g>"


# ------------------------------------------------------------------- recent
def build_recent(days: int = 7) -> str:
    rows = []
    for e in store.get_entries(days):
        hb = ", ".join(_esc(h) for h in e["habits"]) or "<span class='muted'>-</span>"
        note = _esc(e["note"]) or ""
        rows.append(
            f"<tr><td class='mono'>{e['day']}</td>"
            f"<td><span class='chip' style='background:{mood_color(e['mood'])}'>{e['mood']}</span></td>"
            f"<td>{hb}</td><td class='note'>{note}</td></tr>"
        )
    if not rows:
        return ""
    return (
        "<section class='panel'><h2>Recent days</h2>"
        "<table class='recent'><thead><tr><th>Day</th><th>Mood</th>"
        "<th>Habits</th><th>Note</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></section>"
    )


# -------------------------------------------------------------------- shell
CSS = """
* { box-sizing: border-box; }
body { margin:0; background:#0c1016; color:#e6edf3;
  font-family: ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; }
.wrap { max-width: 1040px; margin: 0 auto; padding: 32px 20px 64px; }
h1 { font-size: 30px; margin: 0 0 2px; letter-spacing:-.5px; }
.tagline { color:#8b98a5; margin:0 0 24px; }
h2 { font-size: 15px; text-transform: uppercase; letter-spacing: 1px;
  color:#9fb0c0; margin: 0 0 16px; font-weight:600; }
h2 .sub { text-transform:none; letter-spacing:0; color:#64727f; font-weight:400; font-size:13px; }
.panel { background:#141a22; border:1px solid #1f2731; border-radius:16px;
  padding: 22px 24px; margin-bottom: 20px; }
.tiles { display:grid; grid-template-columns: repeat(4,1fr); gap:14px; margin-bottom:20px; }
.tile { background:#141a22; border:1px solid #1f2731; border-radius:16px; padding:18px; }
.tile-ico { font-size:22px; }
.tile-val { font-size:30px; font-weight:700; margin-top:6px; }
.tile-val .unit { font-size:14px; font-weight:400; color:#8b98a5; }
.tile-label { color:#8b98a5; font-size:13px; margin-top:4px; }
.up { color:#5bc462; font-size:16px; margin-left:6px; }
.down { color:#e5704b; font-size:16px; margin-left:6px; }
.flat { color:#8b98a5; font-size:14px; margin-left:6px; }
.heat { display:block; }
.heat-legend { display:flex; align-items:center; gap:8px; color:#64727f;
  font-size:12px; margin-top:12px; justify-content:flex-end; }
.habit { display:grid; grid-template-columns: 160px 1fr 64px; align-items:center;
  gap:12px; margin-bottom:10px; }
.habit-name { color:#cdd9e5; }
.bar { background:#1f2731; height:12px; border-radius:6px; overflow:hidden; }
.bar-fill { height:100%; background:linear-gradient(90deg,#3f8f47,#72d875); border-radius:6px; }
.habit-val { text-align:right; color:#9fb0c0; font-variant-numeric: tabular-nums; }
.garden { display:block; border-radius:12px; }
.recent { width:100%; border-collapse: collapse; font-size:14px; }
.recent th { text-align:left; color:#64727f; font-weight:600; padding:6px 10px;
  border-bottom:1px solid #1f2731; font-size:12px; text-transform:uppercase; letter-spacing:.5px; }
.recent td { padding:9px 10px; border-bottom:1px solid #161d26; }
.chip { display:inline-block; min-width:26px; text-align:center; padding:2px 6px;
  border-radius:8px; color:#0c1016; font-weight:700; }
.mono { font-variant-numeric: tabular-nums; color:#9fb0c0; }
.note { color:#8b98a5; }
.muted { color:#4a5661; }
.empty { color:#64727f; }
footer { color:#44505c; font-size:12px; text-align:center; margin-top:24px; }

/* log form (used by webapp.py) */
.logform { background:#141a22; border:1px solid #1f2731; border-radius:16px;
  padding:22px 24px; margin-bottom:20px; }
.logform h2 { margin-top:0; }
.fg { margin-bottom:16px; }
.fg > label { display:block; color:#9fb0c0; font-size:13px; margin-bottom:6px; }
.slider-row { display:flex; align-items:center; gap:14px; }
.slider-row input[type=range] { flex:1; accent-color:#5bc462; }
.slider-row output { min-width:28px; text-align:center; font-weight:700;
  font-size:18px; background:#1f2731; border-radius:8px; padding:4px 8px; }
.habits-wrap { display:flex; flex-wrap:wrap; gap:8px; }
.habit-chip { display:inline-flex; align-items:center; gap:6px; background:#1f2731;
  border:1px solid #2a333f; border-radius:999px; padding:6px 12px; cursor:pointer;
  color:#cdd9e5; font-size:14px; user-select:none; }
.habit-chip input { accent-color:#5bc462; }
.logform input[type=text] { width:100%; background:#0f141b; border:1px solid #2a333f;
  color:#e6edf3; border-radius:10px; padding:10px 12px; font-size:14px; }
.save { background:linear-gradient(90deg,#3f8f47,#5bc462); color:#06210b; border:none;
  font-weight:700; font-size:15px; padding:11px 22px; border-radius:10px; cursor:pointer; }
.save:hover { filter:brightness(1.08); }
.save:disabled { opacity:.7; cursor:default; }
.row2 { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
@media (max-width:640px){ .row2{grid-template-columns:1fr;} }
"""


def build_body() -> str:
    """Just the data-driven sections (tiles, garden, heatmap, habits, recent).
    Pulled out so the web app can re-fetch ONLY this after a save and swap it
    in place - that's what makes updates seamless with no page reload."""
    return (
        build_tiles()
        + build_garden()
        + build_heatmap()
        + build_habits()
        + build_recent()
    )


# Progressive-enhancement script: if JS is on, the log form submits via fetch
# and the #content region is swapped in place (no reload). If JS is off, the
# form still works the old way (POST -> redirect -> reload).
LIVE_SCRIPT = """
<script>
document.addEventListener('submit', async function (e) {
  var form = e.target.closest && e.target.closest('form.logform');
  if (!form) return;
  e.preventDefault();
  var btn = form.querySelector('.save');
  if (btn) { btn.disabled = true; btn.textContent = 'Saving...'; }
  try {
    await fetch('/log', { method: 'POST',
      headers: { 'X-Requested-With': 'fetch',
                 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams(new FormData(form)) });
    var html = await (await fetch('/partial')).text();
    document.getElementById('content').innerHTML = html;  // swap form + garden in place
  } catch (err) {
    form.submit();  // fall back to a normal reload if anything goes wrong
  }
});
</script>
"""


def build_dashboard(top_html: str = "", live: bool = False) -> str:
    """Build the full dashboard HTML. `top_html` is optional markup inserted
    just under the title - the web app uses it to inject a 'log today' form,
    while the MCP `show_garden` tool leaves it empty for a clean snapshot.
    `live=True` adds the no-reload update script (web app only)."""
    today = date.today().strftime("%A, %d %B %Y")
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>Mood Garden</title>"
        f"<style>{CSS}</style></head><body><div class='wrap'>"
        "<h1>&#127793; Mood Garden</h1>"
        f"<p class='tagline'>{today} &middot; your habits, growing</p>"
        f"<div id='content'>{top_html}{build_body()}</div>"
        "<footer>Generated locally by your Mood Garden MCP server.</footer>"
        "</div>"
        + (LIVE_SCRIPT if live else "")
        + "</body></html>"
    )


def write_and_open(open_browser: bool = True) -> str:
    html_text = build_dashboard()
    OUT_PATH.write_text(html_text, encoding="utf-8")
    if open_browser:
        webbrowser.open(OUT_PATH.as_uri())
    return str(OUT_PATH)
