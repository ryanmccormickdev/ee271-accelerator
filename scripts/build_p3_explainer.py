#!/usr/bin/env python3
"""Build the Part 3 step-through explainer: docs/site/p3-explainer/index.html (+ data.js, fig/).

    python3 scripts/build_p3_explainer.py

Inputs (nothing is retyped; code and reports are read from the real files):
    docs/p3-explainer/script.md      the narration, with directives that point at code and report lines
    docs/p3-explainer/template.html  the page (HTML + CSS + JS)
    part2/...                        the RTL of each step and the synthesis scripts
    caddy-runs/...                   every synthesis run (results.txt, compile.log, reports/)
    docs/experiments.md              the cycle counts per run (the "Cycles 8/16/32" column)

Script format (docs/p3-explainer/script.md):
    === id | Title | rtl=<folder> | script=<dc_synth.tcl path> | defines=<defines.sv path> | sub=<one-line subtitle>
    ---                              starts a beat (one press of the right arrow)
    @code FILE "text" [#n] [+N | .. "text2"]     highlight lines in the code pane (first line containing "text")
    @report RUN/PATH "text" [#n] [+N | .. "text2"]   open a file under caddy-runs/ and highlight lines
    @mark "a" "b"                    colour these substrings in the highlighted lines and in the narration
    @score RUN                       show this run's numbers in the header (FoM is computed here)
    @chart RUN=label RUN=label ...   a bar chart of FoMs
    @fig path "caption"              a figure (path relative to the repo)
    @set TAB path                    replace a tab's file mid-version (animated like a version change)
    anything else                    narration text: `code`, **bold**, *italic*, "- " bullets, 4-space indent = worked arithmetic
The build stops with an error if a quoted "text" is not found in its file, so the page cannot point at a line
that does not exist.
"""
import difflib, hashlib, html, json, re, shlex, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "p3-explainer"
OUT = ROOT / "docs" / "site" / "p3-explainer"   # committed, so both partners get it
RUNS = ROOT / "caddy-runs"

blobs, diffs, errors = {}, {}, []


def blob(text):
    text = text.replace("\r\n", "\n").rstrip("\n")
    key = hashlib.sha1(text.encode()).hexdigest()[:10]
    blobs[key] = text
    return key


def read(path):
    return Path(path).read_text(errors="replace")


def add_diff(a, b):
    if a is None or a == b or f"{a}>{b}" in diffs:
        return
    sm = difflib.SequenceMatcher(None, blobs[a].split("\n"), blobs[b].split("\n"), autojunk=False)
    diffs[f"{a}>{b}"] = [[t, i1, i2, j1, j2] for t, i1, i2, j1, j2 in sm.get_opcodes()]


# ---------------------------------------------------------------- runs
def cycles_from_log():
    out = {}
    for line in read(ROOT / "docs" / "experiments.md").splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) > 10 and re.fullmatch(r"\d+", cells[1] or ""):
            m = re.fullmatch(r"(\d+)/(\d+)/(\d+)", cells[9])
            if m:
                out[cells[4].split(" ")[0]] = [int(x) for x in m.groups()]
    return out


def parse_results(text):
    r = {}
    lines = text.splitlines()
    try:
        r["period"] = float(lines[0])
    except (ValueError, IndexError):
        return None
    m = re.search(r"slack \((MET|VIOLATED)\)\s+(-?[\d.]+)", text)
    if m:
        r["met"], r["slack"] = m.group(1) == "MET", float(m.group(2))
    m = re.search(r"^Total\s+([\d.e+-]+) uW\s+([\d.e+-]+) uW\s+([\d.e+-]+) nW", text, re.M)
    if m:
        r["internal"], r["switching"], r["leakage"] = float(m.group(1)) / 1e3, float(m.group(2)) / 1e3, float(m.group(3)) / 1e6
    m = re.search(r"Total cell area:\s+([\d.]+)", text)
    if m:
        r["area"] = float(m.group(1))
    return r


def load_runs():
    cyc = cycles_from_log()
    runs = {}
    dirs = [d for d in sorted(RUNS.iterdir()) if d.is_dir() and d.name != "pe"]
    dirs += [d for d in sorted((RUNS / "pe").iterdir()) if d.is_dir()]
    for d in dirs:
        tag = str(d.relative_to(RUNS))
        files = []
        for name in ["results.txt", "compile.log", "dc_synth.tcl"]:
            if (d / name).is_file():
                files.append(name)
        if (d / "reports").is_dir():
            files += [f"reports/{p.name}" for p in sorted((d / "reports").iterdir()) if p.is_file()]
        if not files:
            continue
        run = {"tag": tag, "pe": tag.startswith("pe/"), "files": {f: blob(read(d / f)) for f in files}}
        if (d / "results.txt").is_file():
            res = parse_results(read(d / "results.txt"))
            if res:
                run.update(res)
                c = cyc.get(tag)
                if c and all(k in res for k in ("area", "switching", "leakage")) and not run["pe"]:
                    run["cycles"] = c
                    run["time"] = sum(c) * res["period"]
                    run["fom"] = run["time"] ** 2.3 * res["area"] * (res["switching"] + res["leakage"]) * 1e-15
        runs[tag] = run
    return runs


# ---------------------------------------------------------------- narration markup
def inline(s, marks):
    s = html.escape(s, quote=False)

    def code(m):
        t = html.unescape(m.group(1))
        cls = next((f' class="m{i % 4}"' for i, k in enumerate(marks) if k in t), "")
        return f"<code{cls}>{m.group(1)}</code>"

    s = re.sub(r"`([^`]+)`", code, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", s)
    return s


def markup(lines, marks):
    out, para, pre, ul = [], [], [], []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para), marks) + "</p>")
            para.clear()
        if pre:
            out.append("<pre>" + html.escape("\n".join(pre), quote=False) + "</pre>")
            pre.clear()
        if ul:
            out.append("<ul>" + "".join(f"<li>{inline(x, marks)}</li>" for x in ul) + "</ul>")
            ul.clear()

    for ln in lines:
        if not ln.strip():
            flush()
        elif ln.startswith("    "):
            if para or ul:
                flush()
            pre.append(ln[4:])
        elif ln.startswith("- "):
            if para or pre:
                flush()
            ul.append(ln[2:])
        elif ul and ln.startswith("  "):
            ul[-1] += " " + ln.strip()
        else:
            if pre or ul:
                flush()
            para.append(ln.strip())
    flush()
    return "".join(out)


# ---------------------------------------------------------------- anchors
def find_lines(text, args, where):
    """args: "text" [#n] [+N | .. "text2"]  ->  [start, end] (0-based, inclusive)"""
    lines = text.split("\n")
    pat, rest = args[0], args[1:]
    nth = 1
    if rest and re.fullmatch(r"#\d+", rest[0]):
        nth, rest = int(rest[0][1:]), rest[1:]
    hits = [i for i, l in enumerate(lines) if pat in l]
    if len(hits) < nth:
        errors.append(f"{where}: text not found ({nth}): {pat!r}")
        return [0, 0]
    s = e = hits[nth - 1]
    if rest and re.fullmatch(r"\+\d+", rest[0]):
        e = min(len(lines) - 1, s + int(rest[0][1:]))
    elif len(rest) >= 2 and rest[0] == "..":
        nxt = [i for i in range(s + 1, len(lines)) if rest[1] in lines[i]]
        if not nxt:
            errors.append(f"{where}: range end not found: {rest[1]!r}")
        else:
            e = nxt[0]
    return [s, e]


def parse_script(runs):
    versions, ver, beat = [], None, None
    sticky = {"code": None, "report": None, "score": None}
    last_files = None
    figs = set()

    def close_beat():
        nonlocal beat
        if beat is None:
            return
        beat["html"] = markup(beat.pop("lines"), beat["marks"])
        for k in ("code", "report"):
            if beat[k]:
                beat[k]["fresh"] = True
                sticky[k] = beat[k]
            elif sticky[k]:
                beat[k] = {**sticky[k], "fresh": False}
        if beat["score"]:
            sticky["score"] = beat["score"]
        beat["score"] = sticky["score"]
        ver["beats"].append(beat)
        beat = None

    for n, raw in enumerate(read(SRC / "script.md").splitlines(), 1):
        where = f"script.md:{n}"
        if raw.startswith("==="):
            close_beat()
            parts = [p.strip() for p in raw[3:].split("|")]
            kv = dict(p.split("=", 1) for p in parts[2:])
            files = {p.name: blob(read(p)) for p in sorted((ROOT / kv["rtl"]).glob("*.sv"))}
            if "defines" in kv:
                files["defines.sv"] = blob(read(ROOT / kv["defines"]))
            files["dc_synth.tcl"] = blob(read(ROOT / kv["script"]))
            prev = {k: (last_files or {}).get(k) for k in files}
            for k in files:
                add_diff(prev[k], files[k])
            ver = {"id": parts[0], "title": parts[1], "sub": kv.get("sub", ""), "rtl": kv["rtl"],
                   "fstates": [{"files": files, "prev": prev}], "beats": []}
            versions.append(ver)
            last_files = dict(files)
            if sticky["code"]:
                sticky["code"] = {**sticky["code"], "hl": []}
        elif raw.startswith("---"):
            close_beat()
            beat = {"lines": [], "marks": [], "code": None, "report": None, "score": None, "chart": None,
                    "fs": len(ver["fstates"]) - 1}
        elif raw.startswith("#!") or beat is None:
            continue
        elif raw.startswith("@"):
            try:
                a = shlex.split(raw)
            except ValueError as e:
                errors.append(f"{where}: {e}")
                continue
            cmd, a = a[0], a[1:]
            cur = ver["fstates"][beat["fs"]]
            if cmd == "@code":
                if a[0] not in cur["files"]:
                    errors.append(f"{where}: no such tab {a[0]}")
                    continue
                hl = find_lines(blobs[cur["files"][a[0]]], a[1:], where) if len(a) > 1 else None
                if beat["code"] and beat["code"]["file"] == a[0]:
                    beat["code"]["hl"].append(hl)
                else:
                    beat["code"] = {"file": a[0], "hl": [hl] if hl else []}
            elif cmd == "@report":
                tag, _, f = a[0].partition("/")
                if tag == "pe":
                    sub, _, f = f.partition("/")
                    tag = f"pe/{sub}"
                if tag not in runs or f not in runs[tag]["files"]:
                    errors.append(f"{where}: no such report {a[0]}")
                    continue
                hl = find_lines(blobs[runs[tag]["files"][f]], a[1:], where) if len(a) > 1 else None
                if beat["report"] and beat["report"]["run"] == tag and beat["report"]["file"] == f:
                    beat["report"]["hl"].append(hl)
                else:
                    beat["report"] = {"run": tag, "file": f, "hl": [hl] if hl else []}
            elif cmd == "@mark":
                beat["marks"] += a
            elif cmd == "@score":
                if a[0] not in runs:
                    errors.append(f"{where}: no such run {a[0]}")
                beat["score"] = a[0]
            elif cmd == "@chart":
                beat["chart"] = []
                for item in a:
                    tag, _, label = item.partition("=")
                    if tag not in runs or "fom" not in runs[tag]:
                        errors.append(f"{where}: run {tag} has no FoM")
                    beat["chart"].append({"run": tag, "label": label or tag})
                beat["lines"].append("    \x00chart")
            elif cmd == "@fig":
                p = ROOT / a[0]
                if not p.is_file():
                    errors.append(f"{where}: no such figure {a[0]}")
                    continue
                figs.add(p)
                beat.setdefault("figs", []).append({"src": "fig/" + "_".join(p.parts[-2:]), "cap": a[1] if len(a) > 1 else ""})
            elif cmd == "@set":
                files = dict(cur["files"])
                prev = dict(cur["prev"])
                prev[a[0]] = files[a[0]]
                files[a[0]] = blob(read(ROOT / a[1]))
                add_diff(prev[a[0]], files[a[0]])
                ver["fstates"].append({"files": files, "prev": prev})
                beat["fs"] = len(ver["fstates"]) - 1
                if sticky["code"] and sticky["code"]["file"] == a[0]:
                    sticky["code"] = {**sticky["code"], "hl": []}
                last_files = dict(files)
            else:
                errors.append(f"{where}: unknown directive {cmd}")
        else:
            beat["lines"].append(raw)
    close_beat()
    return versions, figs


def main():
    runs = load_runs()
    versions, figs = parse_script(runs)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(1)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fig").mkdir(exist_ok=True)
    for p in figs:
        shutil.copy(p, OUT / "fig" / "_".join(p.parts[-2:]))
    order = []
    for v in versions:
        for b in v["beats"]:
            for t in ([b["report"]["run"]] if b["report"] else []) + ([b["score"]] if b["score"] else []):
                if t not in order:
                    order.append(t)
    order += [t for t in runs if t not in order]
    data = {"versions": versions, "runs": [runs[t] for t in order], "blobs": blobs, "diffs": diffs}
    (OUT / "data.js").write_text("window.DATA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n")
    shutil.copy(SRC / "template.html", OUT / "index.html")
    nb = sum(len(v["beats"]) for v in versions)
    print(f"{OUT / 'index.html'}: {len(versions)} versions, {nb} beats, {len(runs)} runs, "
          f"{(OUT / 'data.js').stat().st_size / 1e6:.1f} MB of data")
    for t in order:
        r = runs[t]
        if "fom" in r:
            print(f"  {t:34s} {r['period']:.2f} ns  slack {r['slack']:+.4f}  area {r['area']:9.0f}  "
                  f"{r['switching']:.2f}+{r['leakage']:.2f} mW  FoM {r['fom']:.1f}{'' if r['met'] else '  (fails timing)'}")


if __name__ == "__main__":
    main()
