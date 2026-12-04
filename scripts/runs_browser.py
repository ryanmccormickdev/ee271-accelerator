#!/usr/bin/env python3
"""Build a click-through browser of caddy-runs/ as plain HTML pages.

Usage: python3 scripts/runs_browser.py      (then open docs/site/runs-browser/index.html)

The top page is the run table from docs/experiments.md, in log order and grouped by phase. Every folder gets
an index.html that lists its subfolders and files, and every file gets a page showing its text with line
numbers. File pages link to the next and previous file in the folder, and to the same file in the next and
previous run.
"""
import html
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runs_explain as rx  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "caddy-runs"
LOG = REPO / "docs" / "experiments.md"
OUT = REPO / "docs" / "site" / "runs-browser"   # committed, so both partners get it

# Phases of the work: (first row, last row, title)
PHASES = [
    (0, 3, "A. Baseline and clock"),
    (4, 8, "B. RTL changes s2 to s4, whole chip (all fail timing)"),
    (9, 10, "C. Why it won't go faster: flat compile vs PE alone"),
    (11, 18, "D. Operand isolation and the bottom-up flow"),
    (19, 24, "E. The valid bit"),
    (25, 28, "F. Submission runs"),
]

CSS = """
:root { --bg:#fdfdfc; --fg:#1d1d1f; --mute:#6b6b70; --line:#e3e3e0; --link:#1a5fb4; --hi:#f3f3ef;
        --bad:#b42318; --good:#1a7f37; --num:#a0a0a5; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#17181a; --fg:#e6e6e3; --mute:#9a9aa0; --line:#2e3034; --link:#7fb2ff; --hi:#212327;
          --bad:#ff7b72; --good:#56d364; --num:#5d5f64; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.45 -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif; }
main { padding:16px 24px 48px; }
.split { display:grid; grid-template-columns:minmax(0,1fr) minmax(380px,40%); gap:24px; align-items:start; }
.split > aside { position:sticky; top:0; max-height:100vh; overflow-y:auto; padding:12px 16px 40px;
  border-left:1px solid var(--line); font-size:14px; line-height:1.5; }
aside h3 { font-size:13px; text-transform:uppercase; letter-spacing:.04em; color:var(--mute); margin:18px 0 6px; }
aside ul, aside ol { padding-left:18px; margin:4px 0; } aside li { margin:3px 0; } aside p { margin:6px 0; }
.ctx { background:var(--hi); border-radius:6px; padding:8px 10px; margin-bottom:10px; }
.small { font-size:12.5px; color:var(--mute); }
.look { display:inline-block; font-weight:600; font-size:13px; padding:2px 8px; border-radius:10px; margin:2px 0 4px; }
.look.key { background:#ffe8a3; color:#5a3e00; } .look.skim { background:var(--hi); color:var(--fg); }
.look.skip { background:transparent; color:var(--mute); border:1px solid var(--line); }
.hand { border-left:3px solid #e0a100; padding:6px 10px; margin:8px 0; background:var(--hi); border-radius:0 6px 6px 0; }
.note { font-size:13px; margin:6px 0; } details summary { cursor:pointer; color:var(--link); margin-top:14px; }
code.snip { font-size:11.5px; background:none; padding:0; color:var(--mute); }
ul.hits { list-style:none; padding-left:0; } ul.hits li { margin:2px 0; }
pre.diff { font:11.5px/1.45 ui-monospace, Menlo, monospace; overflow-x:auto; background:var(--hi); padding:6px 8px; border-radius:6px; }
pre.diff .dd { color:var(--bad); } pre.diff a.da { color:var(--good); } pre.diff .dh { color:var(--mute); }
@media (max-width:1000px) { .split { grid-template-columns:1fr; } .split > aside { position:static; max-height:none; border-left:0; } }
a { color:var(--link); text-decoration:none; } a:hover { text-decoration:underline; }
h1 { font-size:20px; margin:8px 0 4px; } h2 { font-size:16px; margin:28px 0 8px; }
.crumbs { font-size:14px; color:var(--mute); margin-bottom:4px; }
.meta { color:var(--mute); font-size:13px; margin:2px 0 12px; }
.nav { font-size:13px; margin:6px 0 12px; display:flex; flex-wrap:wrap; gap:6px 18px; }
.nav span { color:var(--mute); }
table { border-collapse:collapse; width:100%; font-size:13.5px; }
th, td { text-align:left; vertical-align:top; padding:5px 10px 5px 0; border-bottom:1px solid var(--line); }
th { color:var(--mute); font-weight:600; white-space:nowrap; }
td.n, th.n { text-align:right; white-space:nowrap; font-variant-numeric:tabular-nums; }
td.tag { white-space:nowrap; font-family:ui-monospace, Menlo, monospace; font-size:13px; }
.bad { color:var(--bad); } .good { color:var(--good); font-weight:600; }
code { font-family:ui-monospace, Menlo, monospace; font-size:12.5px; background:var(--hi); padding:0 3px;
       border-radius:3px; }
ul.ls { list-style:none; padding:0; margin:0; font-family:ui-monospace, Menlo, monospace; font-size:14px; }
ul.ls li { padding:4px 0; border-bottom:1px solid var(--line); display:flex; gap:16px; }
ul.ls li .nm { min-width:260px; } ul.ls li .sz { color:var(--mute); min-width:150px; }
ul.ls li .note { color:var(--mute); font-family:-apple-system, sans-serif; font-size:13px; }
pre.src { margin:0; font:12.5px/1.5 ui-monospace, Menlo, monospace; overflow-x:auto;
          border:1px solid var(--line); border-radius:6px; background:var(--hi); padding:8px 0;
          counter-reset:ln; }
pre.src span { display:block; padding-right:12px; }
pre.src span::before { counter-increment:ln; content:counter(ln); display:inline-block; width:4.5em;
                       padding-right:1em; text-align:right; color:var(--num); user-select:none; }
pre.src span:target { background:rgba(255,200,0,.25); }
"""


def esc(s):
    return html.escape(s, quote=True)


def md_inline(s):
    """The bits of markdown used in the log table: **bold** and `code`."""
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def parse_log():
    """Rows of the run table in docs/experiments.md, as dicts keyed by column header."""
    rows, header = [], None
    for line in LOG.read_text().splitlines():
        if not line.startswith("|"):
            if header:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = cells
        elif set(line) <= set("|- "):
            continue
        else:
            rows.append(dict(zip(header, cells)))
    return rows


def row_folders(tag):
    """Folders (relative to caddy-runs) a log row refers to. A tag with a note in brackets, like
    'final-p16-t1.24 (first attempt)', names a run whose folder was later overwritten, so it gets none."""
    if "(" in tag:
        return []
    parts = [p.strip() for p in tag.split(",")]
    base = parts[0].split("-")[0]
    out = [parts[0]] + [base + p if p.startswith("-") else p for p in parts[1:]]
    return [p for p in out if (RUNS / p).is_dir()]


def is_run(d):
    return (d / "results.txt").exists() or (d / "compile.log").exists()


def page(title, crumbs, body):
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width, initial-scale=1'>"
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body><main>"
            f"<div class=crumbs>{crumbs}</div>{body}</main></body></html>")


def out_dir_page(rel):
    return OUT / rel / "index.html"


def out_file_page(rel):
    return OUT / (str(rel) + ".html")


def link(from_page, to_page, text):
    return f"<a href='{esc(os.path.relpath(to_page, from_page.parent))}'>{text}</a>"


def crumbs_for(rel, here):
    """Breadcrumbs: caddy-runs / pe / s6_isolate-l3-t1.2 / reports"""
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
    try:
        lines = p.read_bytes().count(b"\n")
        return f"{size}, {lines:,} lines"
    except OSError:
        return size


def visible(d):
    return sorted((c for c in d.iterdir() if not c.name.startswith(".")), key=lambda c: (c.is_file(), c.name))


def main():
    rows = parse_log()
    folder_row = {}          # folder -> (row number, change text), first row that names it
    order = []               # run folders in log order
    for r in rows:
        for f in row_folders(r["Tag (runs/)"]):
            folder_row.setdefault(f, (r["#"], r["Change"]))
            if f not in order:
                order.append(f)
    all_runs = sorted(str(d.relative_to(RUNS)) for d in RUNS.rglob("*") if d.is_dir() and is_run(d))
    unlisted = [r for r in all_runs if r not in order]
    order += unlisted

    if OUT.exists():
        shutil.rmtree(OUT)

    # What the explainer panels know about each run
    row_of = {}
    for r in rows:
        for f in row_folders(r["Tag (runs/)"]):
            row_of.setdefault(f, r)
    phase_of = {n: t for lo, hi, t in PHASES for n in range(lo, hi + 1)}
    notes = rx.parse_notes(LOG.read_text())
    ctxs = {}
    for run in order:
        r = row_of.get(run)
        num = int(r["#"]) if r else None
        ctxs[run] = rx.Ctx(run, r, phase_of.get(num), rx.notes_for(notes, num, run), out_file_page, out_dir_page)

    def prev_tcl(run):
        i = order.index(run)
        for j in range(i - 1, -1, -1):
            p = RUNS / order[j] / "dc_synth.tcl"
            if p.exists() and order[j].startswith("pe/") == run.startswith("pe/"):
                return order[j], p.read_text(errors="replace")
        return None

    def run_of(rel):
        """The run folder a path is inside, or None."""
        parts = Path(rel).parts
        for i in range(len(parts), 0, -1):
            cand = str(Path(*parts[:i]))
            if cand in order:
                return cand, str(Path(*parts[i:])) if i < len(parts) else ""
        return None, None

    def neighbour_runs(run, inner, here, is_file):
        """Links to the same path in the previous and next run (in log order) that has it."""
        i = order.index(run)
        out = []
        for label, rng in (("← previous run", range(i - 1, -1, -1)), ("next run →", range(i + 1, len(order)))):
            for j in rng:
                cand = Path(order[j]) / inner if inner else Path(order[j])
                p = RUNS / cand
                if (p.is_file() if is_file else p.is_dir()):
                    tgt = out_file_page(cand) if is_file else out_dir_page(cand)
                    out.append(link(here, tgt, f"{label}: {esc(order[j])}"))
                    break
            else:
                out.append(f"<span>{label}: none</span>")
        return out

    # Folder pages
    for d in [RUNS] + sorted(p for p in RUNS.rglob("*") if p.is_dir()):
        if any(part.startswith(".") for part in d.relative_to(RUNS).parts):
            continue
        rel = d.relative_to(RUNS)
        here = out_dir_page(rel)
        body = ""
        if rel == Path("."):
            body += "<h1>caddy-runs</h1><div class=meta>Design Compiler runs in the order of the log "
            body += f"(<code>docs/experiments.md</code>). Click a run to see its files.</div>"
            body += root_table(rows, here)
            if unlisted:
                body += "<h2>Folders not in the log table</h2><ul class=ls>"
                for u in unlisted:
                    body += f"<li><span class=nm>{link(here, out_dir_page(u), esc(u) + '/')}</span></li>"
                body += "</ul>"
            body += "<h2>All files at this level</h2>"
        else:
            body += f"<h1>{esc(rel.name)}/</h1>"
            run, inner = run_of(rel)
            if str(rel) in folder_row:
                n, change = folder_row[str(rel)]
                body += f"<div class=meta>Log row {esc(n)}: {md_inline(change)}</div>"
            if run:
                body += "<div class=nav>" + " ".join(neighbour_runs(run, inner, here, False)) + "</div>"
        body += "<ul class=ls>"
        for c in visible(d):
            crel = c.relative_to(RUNS)
            if c.is_dir():
                note = ""
                if str(crel) in folder_row:
                    n, change = folder_row[str(crel)]
                    note = f"row {esc(n)} · {md_inline(change)}"
                n_items = len(visible(c))
                body += (f"<li><span class=nm>{link(here, out_dir_page(crel), esc(c.name) + '/')}</span>"
                         f"<span class=sz>{n_items} items</span><span class=note>{note}</span></li>")
            else:
                body += (f"<li><span class=nm>{link(here, out_file_page(crel), esc(c.name))}</span>"
                         f"<span class=sz>{size_text(c)}</span></li>")
        body += "</ul>"
        if str(rel) in ctxs:
            body = f"<div class=split><div>{body}</div><aside>{rx.explain_run_folder(ctxs[str(rel)])}</aside></div>"
        title = "caddy-runs" if rel == Path(".") else f"{rel.name} · caddy-runs"
        crumbs = "" if rel == Path(".") else crumbs_for(rel, here)
        here.parent.mkdir(parents=True, exist_ok=True)
        here.write_text(page(title, crumbs, body))

    # File pages
    for f in sorted(p for p in RUNS.rglob("*") if p.is_file()):
        rel = f.relative_to(RUNS)
        if any(part.startswith(".") for part in rel.parts):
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
        run, inner = run_of(rel)
        body = (f"<h1>{esc(f.name)}</h1><div class=meta>{esc(str(rel))} · {size_text(f)}</div>"
                f"<div class=nav>{' '.join(nav)}</div>")
        if run:
            body += ("<div class=nav>Same file in: " + " ".join(neighbour_runs(run, inner, here, True))
                     + "</div>")
        body += f"<pre class=src>{src}</pre>"
        ctx = ctxs.get(run) if run else None
        panel = rx.explain_file(ctx, rel, here, prev_tcl(run) if run and f.name == "dc_synth.tcl" else None)
        body = f"<div class=split><div>{body}</div><aside>{panel}</aside></div>"
        here.parent.mkdir(parents=True, exist_ok=True)
        here.write_text(page(f"{f.name} · {rel.parent}", crumbs_for(rel, here), body))

    print(OUT / "index.html")


def test_times(r):
    """Each test's run time (cycles × clock period) and their sum, the T in the FoM. Blank if not numeric."""
    try:
        period = float(r["Period (ns)"].strip("*"))
        cycles = [int(c) for c in r["Cycles 8/16/32"].split("/")]
    except ValueError:
        return ""
    t = [c * period for c in cycles]
    return " + ".join(f"{x:,.0f}" for x in t) + f"<br><b>= {sum(t):,.0f}</b>"


def root_table(rows, here):
    by_num = {}
    for r in rows:
        by_num.setdefault(int(r["#"]), r)
    out = ""
    for lo, hi, title in PHASES:
        out += f"<h2>{esc(title)}</h2><table><tr><th class=n>#</th><th>Date</th><th>Run</th><th>Change</th>"
        out += "<th class=n>PEs</th><th class=n>Period</th><th class=n>Cycles 8/16/32</th>"
        out += "<th class=n>Test time 8 + 16 + 32 (ns)</th><th class=n>Area</th>"
        out += "<th class=n>Switch + leak (mW)</th><th class=n>Slack</th><th class=n>FoM</th></tr>"
        for n in range(lo, hi + 1):
            r = by_num.get(n)
            if not r:
                continue
            folders = row_folders(r["Tag (runs/)"])
            tag = ("<br>".join(link(here, out_dir_page(f), esc(f)) for f in folders)
                   if folders else esc(r["Tag (runs/)"]) + "<br><span class=meta>(no folder)</span>")
            slack = r["Worst slack"]
            sl_cls = "bad" if "fail" in slack or "−" in slack else ""
            fom = r["FoM"]
            fom_cls = "good" if fom.startswith("**") else ""
            out += (f"<tr><td class=n>{n}</td><td>{esc(r['Date'])}</td><td class=tag>{tag}</td>"
                    f"<td>{md_inline(r['Change'])}</td><td class=n>{md_inline(r['PEs'])}</td>"
                    f"<td class=n>{md_inline(r['Period (ns)'])}</td>"
                    f"<td class=n>{md_inline(r['Cycles 8/16/32'])}</td><td class=n>{test_times(r)}</td>"
                    f"<td class=n>{md_inline(r['Area (µm²)'])}</td>"
                    f"<td class=n>{md_inline(r['Switching + leakage (mW)'])}</td>"
                    f"<td class='n {sl_cls}'>{md_inline(slack)}</td>"
                    f"<td class='n {fom_cls}'>{md_inline(fom)}</td></tr>")
        out += "</table>"
    return out


if __name__ == "__main__":
    main()
