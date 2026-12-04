#!/usr/bin/env python3
"""Build a plain click-through browser of caddy-runs/: folders, files and their text, nothing else.

Usage: python3 scripts/runs_plain.py      (then open docs/site/caddy-runs/index.html)

The top page lists every run, oldest first, with how long ago it ran. The time is the latest date Design
Compiler wrote in the run's compile.log or reports (caddy's clock, Pacific time), shown relative to when the
page is opened. Folder pages list their contents; file pages show the text with line numbers.
"""
import html
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "caddy-runs"
OUT = REPO / "docs" / "site" / "caddy-runs"
SKIP = {"README.md"}
PACIFIC = timezone(timedelta(hours=-8))   # all runs were in November/December, so PST
DATE = re.compile(r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) +(\d+) "
                  r"(\d\d:\d\d:\d\d) (20\d\d)")

CSS = """
:root { --bg:#fdfdfc; --fg:#1d1d1f; --mute:#6b6b70; --line:#e3e3e0; --link:#1a5fb4; --hi:#f3f3ef; --num:#a0a0a5; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#17181a; --fg:#e6e6e3; --mute:#9a9aa0; --line:#2e3034; --link:#7fb2ff; --hi:#212327; --num:#5d5f64; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.45 -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif; }
main { padding:16px 24px 48px; }
a { color:var(--link); text-decoration:none; } a:hover { text-decoration:underline; }
h1 { font-size:20px; margin:8px 0 12px; }
.crumbs { font-size:14px; color:var(--mute); margin-bottom:4px; }
.meta { color:var(--mute); font-size:13px; margin:2px 0 12px; }
.nav { font-size:13px; margin:6px 0 12px; display:flex; flex-wrap:wrap; gap:6px 18px; }
.nav span { color:var(--mute); }
ul.ls { list-style:none; padding:0; margin:0; font-family:ui-monospace, Menlo, monospace; font-size:14px; }
ul.ls li { padding:4px 0; border-bottom:1px solid var(--line); display:flex; gap:16px; }
ul.ls li .nm { min-width:320px; } ul.ls li .sz { color:var(--mute); }
pre.src { margin:0; font:12.5px/1.5 ui-monospace, Menlo, monospace; overflow-x:auto;
          border:1px solid var(--line); border-radius:6px; background:var(--hi); padding:8px 0; counter-reset:ln; }
pre.src span { display:block; padding-right:12px; }
pre.src span::before { counter-increment:ln; content:counter(ln); display:inline-block; width:4.5em;
                       padding-right:1em; text-align:right; color:var(--num); user-select:none; }
pre.src span:target { background:rgba(255,200,0,.25); }
"""

# Rewrites each <time> to "4 days, 3 hours ago" relative to now, when the page is opened.
JS = """
function ago(ms) {
  var m = Math.floor(ms / 60000), h = Math.floor(m / 60), d = Math.floor(h / 24);
  function u(n, w) { return n + " " + w + (n === 1 ? "" : "s"); }
  if (m < 60) return u(m, "minute") + " ago";
  if (h < 24) return u(h, "hour") + ", " + u(m % 60, "minute") + " ago";
  return u(d, "day") + ", " + u(h % 24, "hour") + " ago";
}
document.querySelectorAll("time").forEach(function (t) { t.textContent = ago(Date.now() - Date.parse(t.dateTime)); });
"""


def esc(s):
    return html.escape(s, quote=True)


def page(title, crumbs, body, script=""):
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width, initial-scale=1'>"
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body><main>"
            f"<div class=crumbs>{crumbs}</div>{body}</main>{script}</body></html>")


def out_dir_page(rel):
    return OUT / rel / "index.html"


def out_file_page(rel):
    return OUT / (str(rel) + ".html")


def link(from_page, to_page, text):
    return f"<a href='{esc(os.path.relpath(to_page, from_page.parent))}'>{text}</a>"


def crumbs_for(rel, here):
    parts = Path(rel).parts
    bits = [link(here, out_dir_page(""), "caddy-runs")]
    for i in range(len(parts)):
        sub = Path(*parts[: i + 1])
        target = out_dir_page(sub) if (RUNS / sub).is_dir() else out_file_page(sub)
        bits.append(link(here, target, esc(parts[i])) if i < len(parts) - 1 else f"<b>{esc(parts[i])}</b>")
    return " / ".join(bits)


def size_text(p):
    n = p.stat().st_size
    size = f"{n} B" if n < 1024 else f"{n / 1024:.1f} KB" if n < 1024 ** 2 else f"{n / 1024 ** 2:.1f} MB"
    lines = p.read_bytes().count(b"\n")
    return f"{size}, {lines:,} lines"


def visible(d):
    return sorted((c for c in d.iterdir() if not c.name.startswith(".") and c.name not in SKIP),
                  key=lambda c: (c.is_file(), c.name))


def is_run(d):
    return (d / "results.txt").exists() or (d / "compile.log").exists()


def run_time(d):
    """Latest date in the run's compile.log and reports, or None if there is none."""
    files = [d / "compile.log"] + sorted((d / "reports").glob("*"))
    stamps = []
    for f in files:
        if f.is_file():
            for mon, day, hms, year in DATE.findall(f.read_text(errors="replace")):
                stamps.append(datetime.strptime(f"{year} {mon} {day} {hms}", "%Y %b %d %H:%M:%S")
                              .replace(tzinfo=PACIFIC))
    return max(stamps) if stamps else None


def ago_text(t, now):
    """Same wording as the page script, for the build-time fallback."""
    m = int((now - t).total_seconds() // 60)
    h, d = m // 60, m // 1440
    u = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    if m < 60:
        return u(m, "minute") + " ago"
    if h < 24:
        return f"{u(h, 'hour')}, {u(m % 60, 'minute')} ago"
    return f"{u(d, 'day')}, {u(h % 24, 'hour')} ago"


def main():
    runs = [str(d.relative_to(RUNS)) for d in RUNS.rglob("*") if d.is_dir() and is_run(d)]
    times = {r: run_time(RUNS / r) for r in runs}
    # A run with no date in its files goes right after the run before it in name order, marked as estimated
    estimated = set()
    for r in sorted(runs):
        if times[r] is None:
            prev = [times[q] for q in sorted(runs) if q < r and times[q]]
            times[r] = prev[-1] + timedelta(minutes=1) if prev else min(t for t in times.values() if t)
            estimated.add(r)
    order = sorted(runs, key=lambda r: times[r])
    now = datetime.now(PACIFIC)

    if OUT.exists():
        shutil.rmtree(OUT)

    def run_of(rel):
        parts = Path(rel).parts
        for i in range(len(parts), 0, -1):
            cand = str(Path(*parts[:i]))
            if cand in order:
                return cand, str(Path(*parts[i:])) if i < len(parts) else ""
        return None, None

    def neighbour_runs(run, inner, here, is_file):
        i = order.index(run)
        out = []
        for label, rng in (("← previous run", range(i - 1, -1, -1)), ("next run →", range(i + 1, len(order)))):
            for j in rng:
                cand = Path(order[j]) / inner if inner else Path(order[j])
                p = RUNS / cand
                if p.is_file() if is_file else p.is_dir():
                    tgt = out_file_page(cand) if is_file else out_dir_page(cand)
                    out.append(link(here, tgt, f"{label}: {esc(order[j])}"))
                    break
            else:
                out.append(f"<span>{label}: none</span>")
        return out

    # Top page: every run, oldest first, with how long ago it ran
    here = out_dir_page("")
    body = "<h1>caddy-runs</h1><ul class=ls>"
    for r in order:
        when = ("about " if r in estimated else "") + ago_text(times[r], now)
        body += (f"<li><span class=nm>{link(here, out_dir_page(r), esc(r) + '/')}</span>"
                 f"<span class=sz><time datetime='{times[r].isoformat()}'>{when}</time></span></li>")
    for f in visible(RUNS):
        if f.is_file():
            body += f"<li><span class=nm>{link(here, out_file_page(f.relative_to(RUNS)), esc(f.name))}</span></li>"
    body += "</ul>"
    here.parent.mkdir(parents=True, exist_ok=True)
    here.write_text(page("caddy-runs", "", body, f"<script>{JS}</script>"))

    # Folder pages
    for d in sorted(p for p in RUNS.rglob("*") if p.is_dir()):
        rel = d.relative_to(RUNS)
        if any(part.startswith(".") for part in rel.parts):
            continue
        here = out_dir_page(rel)
        body = f"<h1>{esc(rel.name)}/</h1>"
        run, inner = run_of(rel)
        if run:
            body += "<div class=nav>" + " ".join(neighbour_runs(run, inner, here, False)) + "</div>"
        body += "<ul class=ls>"
        for c in visible(d):
            crel = c.relative_to(RUNS)
            if c.is_dir():
                body += (f"<li><span class=nm>{link(here, out_dir_page(crel), esc(c.name) + '/')}</span>"
                         f"<span class=sz>{len(visible(c))} items</span></li>")
            else:
                body += (f"<li><span class=nm>{link(here, out_file_page(crel), esc(c.name))}</span>"
                         f"<span class=sz>{size_text(c)}</span></li>")
        body += "</ul>"
        here.parent.mkdir(parents=True, exist_ok=True)
        here.write_text(page(f"{rel.name} · caddy-runs", crumbs_for(rel, here), body))

    # File pages
    for f in sorted(p for p in RUNS.rglob("*") if p.is_file()):
        rel = f.relative_to(RUNS)
        if any(part.startswith(".") for part in rel.parts) or f.name in SKIP:
            continue
        here = out_file_page(rel)
        raw = f.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        src = "".join(f"<span id=L{i}>{esc(l) or ' '}</span>" for i, l in enumerate(lines, 1))
        sibs = [c for c in visible(f.parent) if c.is_file()]
        k = sibs.index(f)
        nav = []
        if k > 0:
            nav.append(link(here, out_file_page(sibs[k - 1].relative_to(RUNS)), f"← {esc(sibs[k - 1].name)}"))
        nav.append(link(here, out_dir_page(rel.parent), "up to folder"))
        if k + 1 < len(sibs):
            nav.append(link(here, out_file_page(sibs[k + 1].relative_to(RUNS)), f"{esc(sibs[k + 1].name)} →"))
        body = (f"<h1>{esc(f.name)}</h1><div class=meta>{esc(str(rel))} · {size_text(f)}</div>"
                f"<div class=nav>{' '.join(nav)}</div>")
        run, inner = run_of(rel)
        if run:
            body += "<div class=nav>Same file in: " + " ".join(neighbour_runs(run, inner, here, True)) + "</div>"
        body += f"<pre class=src>{src}</pre>"
        here.parent.mkdir(parents=True, exist_ok=True)
        here.write_text(page(f"{f.name} · {rel.parent}", crumbs_for(rel, here), body))

    print(OUT / "index.html")


if __name__ == "__main__":
    main()
