"""Read the numbers out of one synthesis run folder (Synopsys Design Compiler reports).

Every number on the page comes through here. Nothing is typed in by hand: if a report is missing
or a line is not where it is expected, the build stops with a message naming the file.
The parsers only pick out numbers, design names and instance names; they never copy the library
path lines (those contain a login name) and never open compile.log. Stdlib only.
"""
import os
import re


class ReportError(Exception):
    pass


def _read(run, *parts, required=True):
    path = os.path.join(run, *parts)
    if not os.path.exists(path):
        if required:
            raise ReportError(f"missing report: {path}")
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def _num(text, label, name, cast=float):
    m = re.search(r"^\s*" + re.escape(label) + r"\s*[:=]?\s*(-?[\d.]+(?:e[+-]?\d+)?)", text, re.M)
    if not m:
        raise ReportError(f"{name}: no line '{label}'")
    return cast(m.group(1))


def parse_area(text, name):
    out = dict(
        design=re.search(r"^Design : (\S+)", text, re.M).group(1),
        ports=_num(text, "Number of ports:", name, int),
        nets=_num(text, "Number of nets:", name, int),
        cells=_num(text, "Number of cells:", name, int),
        comb_cells=_num(text, "Number of combinational cells:", name, int),
        seq_cells=_num(text, "Number of sequential cells:", name, int),
        macros=_num(text, "Number of macros/black boxes:", name, int),
        bufinv_cells=_num(text, "Number of buf/inv:", name, int),
        comb_area=_num(text, "Combinational area:", name),
        bufinv_area=_num(text, "Buf/Inv area:", name),
        seq_area=_num(text, "Noncombinational area:", name),
        macro_area=_num(text, "Macro/Black Box area:", name),
        total_area=_num(text, "Total cell area:", name),
    )
    return out


def parse_area_hier(text, name):
    """Rows of the 'Hierarchical area distribution' table."""
    rows = []
    body = text.split("Hierarchical cell", 1)
    if len(body) != 2:
        raise ReportError(f"{name}: no hierarchical table")
    for line in body[1].splitlines():
        m = re.match(r"^(\S+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(\S+)\s*$", line)
        if m:
            rows.append(dict(inst=m.group(1), total=float(m.group(2)), pct=float(m.group(3)), comb=float(m.group(4)),
                             seq=float(m.group(5)), bbox=float(m.group(6)), design=m.group(7)))
    if not rows:
        raise ReportError(f"{name}: hierarchical table is empty")
    return rows


def parse_qor(text, name):
    return dict(
        levels=_num(text, "Levels of Logic:", name),
        path_length=_num(text, "Critical Path Length:", name),
        slack=_num(text, "Critical Path Slack:", name),
        period=_num(text, "Critical Path Clk Period:", name),
        tns=_num(text, "Total Negative Slack:", name),
        violating=_num(text, "No. of Violating Paths:", name),
        hold_violations=_num(text, "No. of Hold Violations:", name),
        hier_cells=_num(text, "Hierarchical Cell Count:", name, int),
        leaf_cells=_num(text, "Leaf Cell Count:", name, int),
        bufinv_cells=_num(text, "Buf/Inv Cell Count:", name, int),
        buf_cells=_num(text, "Buf Cell Count:", name, int),
        inv_cells=_num(text, "Inv Cell Count:", name, int),
        comb_cells=_num(text, "Combinational Cell Count:", name, int),
        seq_cells=_num(text, "Sequential Cell Count:", name, int),
        macros=_num(text, "Macro Count:", name, int),
        nets=_num(text, "Total Number of Nets:", name, int),
    )


_UNIT = {"mW": 1e3, "uW": 1.0, "nW": 1e-3, "W": 1e6, "pW": 1e-6}


def _power_line(text, label, name):
    m = re.search(re.escape(label) + r"\s*=\s*([\d.eE+-]+)\s*(mW|uW|nW|pW|W)", text)
    if not m:
        raise ReportError(f"{name}: no line '{label}'")
    return float(m.group(1)) * _UNIT[m.group(2)]


def parse_power(text, name):
    """All values in microwatts."""
    out = dict(
        design=re.search(r"^Design : (\S+)", text, re.M).group(1),
        voltage=_num(text, "Global Operating Voltage =", name),
        internal=_power_line(text, "Cell Internal Power", name),
        switching=_power_line(text, "Net Switching Power", name),
        dynamic=_power_line(text, "Total Dynamic Power", name),
        leakage=_power_line(text, "Cell Leakage Power", name),
        groups={},
    )
    for line in text.splitlines():
        m = re.match(r"^(io_pad|memory|black_box|clock_network|register|sequential|combinational)\s+"
                     r"([\d.eE+-]+)\s+([\d.eE+-]+)\s+([\d.eE+-]+)\s+([\d.eE+-]+)\s+\(\s*([\d.]+)%\)", line)
        if m:
            out["groups"][m.group(1)] = dict(internal=float(m.group(2)), switching=float(m.group(3)),
                                             leakage=float(m.group(4)) * 1e-3, total=float(m.group(5)), pct=float(m.group(6)))
    m = re.search(r"^Total\s+([\d.eE+-]+)\s+uW\s+([\d.eE+-]+)\s+uW\s+([\d.eE+-]+)\s+nW\s+([\d.eE+-]+)\s+uW", text, re.M)
    if not m or not out["groups"]:
        raise ReportError(f"{name}: no power table")
    out["total"] = float(m.group(4))
    out["analysis_effort"] = (re.search(r"-analysis_effort (\w+)", text) or [None, ""])[1]
    out["unannotated"] = bool(re.search(r"unannotated primary inputs", text))
    return out


def parse_power_hier(text, name):
    """Rows of report_power -hier: switching, internal, total in microwatts; leakage converted to microwatts."""
    rows = []
    for line in text.splitlines():
        m = re.match(r"^\s*(\S+)(?:\s+\((\S+)\))?\s+([\d.eE+-]+)\s+([\d.eE+-]+)\s+([\d.eE+-]+)\s+([\d.eE+-]+)\s+([\d.]+)\s*$", line)
        if m and not m.group(1).startswith("-"):
            rows.append(dict(inst=m.group(1), design=m.group(2) or m.group(1), switching=float(m.group(3)),
                             internal=float(m.group(4)), leakage=float(m.group(5)) * 1e-3, total=float(m.group(6)),
                             pct=float(m.group(7))))
    if not rows:
        raise ReportError(f"{name}: no hierarchy rows")
    return rows


def parse_timing(text, name):
    """Every path in a report_timing file. Delays in nanoseconds."""
    paths = []
    chunks = re.split(r"^\s*Startpoint:", text, flags=re.M)[1:]
    for ch in chunks:
        start = ch.split()[0]
        end = re.search(r"Endpoint:\s*(\S+)", ch).group(1)
        points = []
        for line in ch.splitlines():
            m = re.match(r"^\s+(\S+)\s+\((\w+)\)\s+(-?[\d.]+)\s+(?:#\s+)?(-?[\d.]+)\s+([rf])\s*$", line)
            if m:
                points.append(dict(pin=m.group(1), cell=m.group(2), incr=float(m.group(3)), at=float(m.group(4)), edge=m.group(5)))
        arrival = re.search(r"data arrival time\s+(-?[\d.]+)", ch)
        required = re.search(r"data required time\s+(-?[\d.]+)", ch)
        setup = re.search(r"library setup time\s+(-?[\d.]+)", ch)
        slack = re.search(r"slack \((\w+)\)\s+(-?[\d.]+)", ch)
        clocks = re.findall(r"clock \w+ \(rise edge\)\s+(-?[\d.]+)\s+(-?[\d.]+)", ch)
        if not (points and arrival and required and slack and len(clocks) >= 2):
            raise ReportError(f"{name}: could not read the path starting at {start}")
        # the points after the arrival line belong to the capture clock, not the data path
        data = []
        for p in points:
            data.append(p)
            if abs(p["at"] - float(arrival.group(1))) < 1e-9 and p["pin"].rsplit("/", 1)[0] == end:
                break
        paths.append(dict(start=start, end=end, points=data, arrival=float(arrival.group(1)),
                          required=float(required.group(1)), setup=abs(float(setup.group(1))) if setup else None,
                          slack=float(slack.group(2)), met=slack.group(1) == "MET", period=float(clocks[1][0])))
    if not paths:
        raise ReportError(f"{name}: no timing paths")
    return paths


def parse_power_nets(text, name):
    rows = []
    for line in text.splitlines():
        m = re.match(r"^(\S+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*(\w?)\s*$", line)
        if m:
            rows.append(dict(net=m.group(1), load=float(m.group(2)), prob=float(m.group(3)), rate=float(m.group(4)),
                             power=float(m.group(5)), default=m.group(6) == "d"))
    return rows


def parse_results(text):
    lines = text.splitlines()
    return dict(period=float(lines[0]), error_flag=lines[1].strip() if len(lines) > 1 else "")


def strip_pe(name):
    """g_pe[3].u_pe/U5013/ZN -> (3, 'U5013/ZN'); names outside a PE come back as (None, name)."""
    m = re.match(r"^g_pe\[(\d+)\]\.u_pe/(.*)$", name)
    return (int(m.group(1)), m.group(2)) if m else (None, name)


def load(run):
    """Everything the page needs from one run folder."""
    r = {}
    r["run"] = os.path.basename(os.path.normpath(run))
    r["results"] = parse_results(_read(run, "results.txt"))
    r["area"] = parse_area(_read(run, "reports", "area_report"), "area_report")
    r["hier"] = parse_area_hier(_read(run, "reports", "area_report_hier"), "area_report_hier")
    r["qor"] = parse_qor(_read(run, "reports", "qor_report"), "qor_report")
    r["power"] = parse_power(_read(run, "reports", "power_report"), "power_report")
    r["power_hier"] = parse_power_hier(_read(run, "reports", "power_report_hier"), "power_report_hier")
    top20 = _read(run, "reports", "timing_top20", required=False)
    r["paths"] = parse_timing(top20 if top20 else _read(run, "reports", "timing_report_maxsm"),
                              "timing_top20" if top20 else "timing_report_maxsm")
    r["paths_source"] = "timing_top20" if top20 else "timing_report_maxsm"
    pe_area = _read(run, "reports", "pe_alone_area", required=False)
    r["pe_area"] = parse_area(pe_area, "pe_alone_area") if pe_area else None
    pe_power = _read(run, "reports", "pe_alone_power", required=False)
    r["pe_power"] = parse_power(pe_power, "pe_alone_power") if pe_power else None
    pe_timing = _read(run, "reports", "pe_alone_timing", required=False)
    r["pe_paths"] = parse_timing(pe_timing, "pe_alone_timing") if pe_timing else None
    nets = _read(run, "reports", "power_nets", required=False)
    r["power_nets"] = parse_power_nets(nets, "power_nets") if nets else []
    # consistency between reports of the same run
    if abs(r["area"]["total_area"] - sum(x["total"] for x in r["hier"] if x["inst"] != r["area"]["design"])
           - next(x["comb"] + x["seq"] for x in r["hier"] if x["inst"] == r["area"]["design"])) > 0.01:
        raise ReportError("area_report_hier does not add up to the total cell area")
    if abs(r["qor"]["period"] - r["results"]["period"]) > 1e-6:
        raise ReportError("clock period differs between results.txt and qor_report")
    return r
