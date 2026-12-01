"""Build docs/chip-explorer.html: a zoomable explorer of one synthesized run of the accelerator.

    python3 docs/chip-explorer-src/build.py [run folder]

The run folder is a synthesis result with results.txt, reports/, logical/ and defines.sv
(default: caddy-runs/s8_valid-p16-t1.24-l3-bu). The page is one self-contained file: no network.

Where things come from
  numbers ............ the run folder's reports, read by reports.py (nothing is typed in)
  RTL snippets ....... the run folder's own logical/*.sv, found by pattern (content.py)
  flip-flop bits ..... counted from the RTL's declarations and defines.sv
  cells .............. cells.py: each standard cell written once as a transistor netlist
  schematics ......... schematic.py, drawn from that netlist
  stick diagrams ..... sticks.py, placed and wired from that netlist
  whole-chip map ..... netlist.py: <run folder>/netlist/top.mapped.v, the netlist Design Compiler wrote for
                       the run (read by vlog.py), drawn cell by cell with sticks.py tiles. If the file is not
                       there: the same RTL synthesized locally with Yosys (if on PATH), clearly labelled.
  optional extras .... docs/synthesis-src/lib_facts.json (library cell areas and function strings,
                       recorded from the open NanGate Liberty file) and docs/experiments.md
                       (cycle counts, for the figure of merit). The page works without either.

Checks; the build stops if one fails
  1. every cell's transistor network is evaluated at switch level for every input combination
     (flip-flops: every reachable state and every single-input change) against a reference
  2. three deliberately broken cells must be REJECTED by that same check
  3. every stick diagram is a shared-diffusion order in both rows, and the finished drawing is
     read back (transistors = poly crossing diffusion, connections = touching sticks and contacts)
     and compared with the netlist
  4. where the Liberty facts are available, each cell's reference function equals the library's
  5. the map, Design Compiler netlist: every cell type is a cell of cells.py with exactly the pins the
     netlist uses; cells and flip-flops per PE, cells, flip-flops and buffers/inverters on the chip, and
     the summed library cell areas all equal the reports; the cells of the reported critical path exist
     under the same names and types; one PE simulated with cells.py's functions agrees, cycle by cycle on
     random inputs, with a Yosys netlist of the same RTL (and a deliberately wrong function is noticed).
     Yosys fallback: each Yosys gate type equals, by Yosys's own definition, the cell it is drawn as.
     Either way every map tile passes check 3 again.
  6. report numbers that appear in two reports agree; no placeholder survives into the page;
     the page makes no network request and contains no login name from the report headers
Stdlib only.
"""
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import cells as cells_mod      # noqa: E402
import netlist as netlist_mod  # noqa: E402
import content                 # noqa: E402
import reports                 # noqa: E402
import schematic               # noqa: E402
import sticks                  # noqa: E402

DEFAULT_RUN = os.path.join(REPO, "caddy-runs", "s8_valid-p16-t1.24-l3-bu")
PATH_CELLS_FIRST = ["INV", "NAND2", "NOR2", "AOI21", "OAI21", "OAI22", "OAI211", "XNOR2", "MUX2", "FA", "DFF", "DFFR"]


def die(msg):
    sys.exit("chip-explorer build failed: " + msg)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


# ------------------------------------------------------------------ RTL
def load_rtl(run):
    folder = os.path.join(run, "logical")
    if not os.path.isdir(folder):
        die(f"no RTL in {folder}")
    rtl = {name: read(os.path.join(folder, name)).splitlines() for name in sorted(os.listdir(folder)) if name.endswith(".sv")}
    defines = {}
    dpath = os.path.join(run, "defines.sv")
    if not os.path.exists(dpath):
        die(f"missing {dpath}")
    for m in re.finditer(r"^`define\s+(\w+)\s+(\d+)\s*$", read(dpath), re.M):
        defines[m.group(1)] = int(m.group(2))
    return rtl, defines


def snippet(rtl, spec):
    name, first, last = spec
    if name not in rtl:
        die(f"RTL file {name} not in the run folder")
    lines = rtl[name]
    start = next((i for i, l in enumerate(lines) if re.search(first, l)), None)
    if start is None:
        die(f"{name}: no line matching {first!r} (the RTL changed; update content.py)")
    end = next((i for i in range(start, len(lines)) if re.search(last, lines[i])), None)
    if end is None:
        die(f"{name}: no line matching {last!r} after line {start + 1}")
    chunk = lines[start:end + 1]
    indent = min(len(l) - len(l.lstrip()) for l in chunk if l.strip())
    return dict(file=name, start=start + 1, lines=[l[indent:].rstrip() for l in chunk])


def rtl_facts(rtl, defines):
    pe = "\n".join(rtl["processing_element.sv"])
    top = "\n".join(rtl["top.sv"])
    m = re.search(r"localparam int LAT\s*=\s*(\d+);", top)
    if not m:
        die("top.sv: LAT not found")
    lat = int(m.group(1))
    flags = re.search(r"logic\s+(mul8\s*,[^;]*);", pe)
    cflags = re.search(r"logic\s+(c_rnd\s*,[^;]*);", pe)
    if not flags or not cflags:
        die("processing_element.sv: flag declarations not found")
    n_flags, n_cflags = len(flags.group(1).split(",")), len(cflags.group(1).split(","))
    need = ["PE_COUNT", "PE_INPUT_BITWIDTH", "PE_ACCUMULATION_BITWIDTH", "PE_OUTPUT_BITWIDTH", "PE_MODE_BITWIDTH",
            "PE_VALUE_BITWIDTH", "MEM0_BITWIDTH", "MEM1_BITWIDTH", "MEM2_BITWIDTH", "MEM0_DEPTH", "MEM1_DEPTH", "MEM2_DEPTH",
            "IMEM_DEPTH", "FULL_INSTRUCTION_BITWIDTH"]
    for k in need:
        if k not in defines:
            die(f"defines.sv: {k} not found")
    d = defines
    # the registers the PE's RTL declares (names on the left of <= in an always_ff)
    for reg in ("m_q", "v_q", "prod_pipe", "c_mode", "c_shift", "acc", "out"):
        if not re.search(r"\b" + reg + r"\s*<=", pe):
            die(f"processing_element.sv: register {reg} not found")
    bits = dict(opreg=2 * d["PE_INPUT_BITWIDTH"] + n_flags, pipe=d["PE_ACCUMULATION_BITWIDTH"] * (lat - 1),
                decode=n_cflags + d["PE_MODE_BITWIDTH"] + d["PE_VALUE_BITWIDTH"], acc=d["PE_ACCUMULATION_BITWIDTH"],
                out=d["PE_OUTPUT_BITWIDTH"])
    return dict(lat=lat, n_flags=n_flags, n_cflags=n_cflags, bits=bits, rtl_ff=sum(bits.values()),
                pe_count=d["PE_COUNT"], in_bits=d["PE_INPUT_BITWIDTH"], acc_bits=d["PE_ACCUMULATION_BITWIDTH"],
                out_bits=d["PE_OUTPUT_BITWIDTH"], mode_bits=d["PE_MODE_BITWIDTH"], value_bits=d["PE_VALUE_BITWIDTH"],
                mem0_bits=d["MEM0_BITWIDTH"], defines=d)


# ------------------------------------------------------------------ cells
def expr_text(expr, kind):
    """A pull-down network as 'when is there a path': series is AND (.), parallel is OR (+).
    For a pull-up network every input is inverted, because a PMOS conducts on a 0."""
    if isinstance(expr, str):
        return ("!" if kind == "p" else "") + expr
    parts = []
    for k in expr[1:]:
        t = expr_text(k, kind)
        if not isinstance(k, str) and k[0] == "P" and expr[0] == "S":
            t = "(" + t + ")"
        parts.append(t)
    return (" · " if expr[0] == "S" else " + ").join(parts)


def build_cells(lib_facts):
    lib = cells_mod.library()
    out, log, plans, no_fn = {}, [], {}, []
    lib_cells = (lib_facts or {}).get("cells", {})
    areas = (lib_facts or {}).get("all_areas", {})
    n_lib = 0
    for name, cell in lib.items():
        try:
            table = cells_mod.check_cell(cell)
            got = cells_mod.check_against_liberty(cell, lib_cells)
            n_lib += got
            if lib_cells and cell.fn is not None and not got:
                no_fn.append(name)
            drawing = sticks.build(cell)
        except (cells_mod.EvalError, sticks.StickError) as e:
            die(str(e))
        plans[name] = drawing["plan"]
        nets = cell.nets
        states = [dict(v="".join("z" if s["vals"][n] is None else str(s["vals"][n]) for n in nets),
                       on="".join("1" if t.name in s["on"] else "0" for t in cell.trans)) for s in table["states"]]
        stages = []
        for sd, st in zip(cell.stage_defs, cell.stages):
            if sd[0] == "gate":
                stages.append(dict(kind="gate", out=sd[1], caption=sd[4], up=expr_text(sd[2], "p"), down=expr_text(sd[3], "n")))
            else:
                stages.append(dict(kind="tg", a=sd[1], b=sd[2], caption=sd[5], ng=sd[3], pg=sd[4]))
        f = drawing["facts"]
        out[name] = dict(
            name=name, title=cell.title, family=cell.family, inputs=cell.inputs, outputs=cell.outputs, nets=nets,
            trans=[dict(name=t.name, kind=t.kind, gate=t.gate, a=t.a, b=t.b, stage=t.stage) for t in cell.trans],
            stages=stages, states=states, next=table["trans"], init=table["init"], sequential=cell.fn is None,
            sym=schematic.symbol_svg(cell), schem=schematic.schematic_svg(cell), stick=drawing["svg"],
            rows=drawing["rows"], facts=f, note=content.CELL_NOTES.get(name, ""),
            family_note=content.FAMILY_NOTE.get(cell.family, ""),
            wires=sorted({w["net"] for w in drawing["plan"].wires}),
            areas={k: v for k, v in areas.items() if re.fullmatch(re.escape(name) + r"_X\d+", k)},
        )
        log.append(f"  {name:7s} {len(cell.trans):2d} transistors, {table['n_checked']:3d} cases, "
                   f"stick: {f['columns']} columns, {f['spacers']} diffusion break(s), {f['contacts']} contacts")
    # the lecture's worked example: the two AND inputs are neighbours and the third input is at one end
    order = [p for p, _ in out["AOI21"]["facts"]["order"]]
    if order[0] != "A" and order[-1] != "A":
        die("AOI21 order no longer has the lecture's shape; update its note in content.py")
    if no_fn:
        log.append("  no function string in the recorded library facts for: " + ", ".join(no_fn))
    return out, log, n_lib, plans


def negative_tests():
    """The checks must be able to fail. Three broken cells; each must be rejected."""
    S, P, Cell = cells_mod.S, cells_mod.P, cells_mod.Cell
    broken = [
        ("NAND2 with the pull-down in parallel (a short for A1 != A2)",
         Cell("X1", "", ["A1", "A2"], ["ZN"], [("gate", "ZN", P("A1", "A2"), P("A1", "A2"), "")],
              fn=lambda A1, A2: {"ZN": not (A1 and A2)})),
        ("AOI21 wired as OAI21 (wrong truth table)",
         Cell("X2", "", ["A", "B1", "B2"], ["ZN"], [("gate", "ZN", P(S("B1", "B2"), "A"), S(P("B1", "B2"), "A"), "")],
              fn=lambda A, B1, B2: {"ZN": not (A or (B1 and B2))})),
        ("flip-flop whose slave gate opens on the wrong clock level",
         Cell("X3", "", ["D", "CK"], ["Q"],
              [("gate", "CKN", "CK", "CK", ""), ("tg", "D", "m", "CKN", "CK", ""), ("gate", "mb", "m", "m", ""),
               ("gate", "m", S("mb", "CKN"), S("CK", "mb"), ""), ("tg", "mb", "s", "CKN", "CK", ""),
               ("gate", "Q", "s", "s", ""), ("gate", "s", S("Q", "CK"), S("CKN", "Q"), "")],
              seq=cells_mod._dff_model)),
    ]
    for what, cell in broken:
        try:
            cells_mod.check_cell(cell)
        except cells_mod.EvalError:
            continue
        die(f"self-test: the switch-level check accepted a broken cell ({what})")
    # and the layout check: move one contact off its diffusion, and swap two gate labels
    good = cells_mod.library()["AOI21"]
    plan = sticks.best_plan(good)
    g = sticks.geometry(good, plan)
    bad = json.loads(json.dumps(g))
    polys = [s for s in bad["segs"] if s["layer"] == "poly" and s.get("real")]
    polys[0]["gate"], polys[1]["gate"] = polys[1]["gate"], polys[0]["gate"]
    try:
        if sticks.extract(bad) == good.netlist():
            die("self-test: swapping two gates in the stick diagram went unnoticed")
    except sticks.StickError:
        pass
    bad = json.loads(json.dumps(g))
    wire = next(s for s in bad["segs"] if s["layer"] == "m1" and s["y1"] == s["y2"])
    bad["segs"].remove(wire)
    try:
        sticks.extract(bad)
        die("self-test: a missing wire in the stick diagram went unnoticed")
    except sticks.StickError:
        pass
    return len(broken) + 2


# ------------------------------------------------------------------ paths
def build_paths(rep, cells, areas):
    groups, order = {}, []
    for p in rep["paths"]:
        key = tuple((reports.strip_pe(x["pin"])[1], x["cell"], x["incr"], x["at"]) for x in p["points"])
        pe = reports.strip_pe(p["start"])[0]
        if key not in groups:
            groups[key] = dict(path=p, pes=[])
            order.append(key)
        groups[key]["pes"].append(pe)
    out = []
    for key in order:
        p, pes = groups[key]["path"], groups[key]["pes"]
        pts = p["points"]
        gates = []
        i = 0
        while i < len(pts):
            x = pts[i]
            inst, pin = reports.strip_pe(x["pin"])[1].rsplit("/", 1)
            m = re.fullmatch(r"(\w+?)_X(\d+)", x["cell"])
            kind, drive = (m.group(1), int(m.group(2))) if m else (x["cell"], None)
            role = "gate"
            incr = x["incr"]
            if i == 0 and pin == "CK" and i + 1 < len(pts) and pts[i + 1]["pin"].rsplit("/", 1)[0] == x["pin"].rsplit("/", 1)[0]:
                i += 1
                x = pts[i]
                pin, incr, role = x["pin"].rsplit("/", 1)[1], x["incr"], "launch"
            elif i == len(pts) - 1:
                role = "capture"
            gates.append(dict(inst=inst, pin=pin, cell=x["cell"], kind=kind, drive=drive, incr=round(incr, 4), at=round(x["at"], 4),
                              edge=x["edge"], role=role, known=kind in cells, area=areas.get(x["cell"])))
            i += 1
        total = sum(g["incr"] for g in gates)
        if abs(total - p["arrival"]) > 0.002:
            die(f"path increments add up to {total:.4f}, the report says {p['arrival']:.4f}")
        out.append(dict(start=reports.strip_pe(p["start"])[1], end=reports.strip_pe(p["end"])[1], gates=gates,
                        arrival=p["arrival"], required=p["required"], setup=p["setup"], slack=p["slack"], met=p["met"],
                        period=p["period"], pes=sorted(x for x in pes if x is not None), n=len(pes)))
    return out


def figure_of_merit(rep):
    """Optional: the course's figure of merit needs cycle counts, which are not in the synthesis
    reports. If docs/experiments.md has a row for this run, take the three counts from it."""
    path = os.path.join(REPO, "docs", "experiments.md")
    if not os.path.exists(path):
        return None
    lines = read(path).splitlines()
    head = next((l for l in lines if l.startswith("| # |")), None)
    row = next((l for l in lines if l.startswith("|") and f"| {rep['run']} |" in l), None)
    if not head or not row:
        return None
    cols = [c.strip() for c in head.strip("|").split("|")]
    vals = [c.strip() for c in row.strip("|").split("|")]
    try:
        cyc = [int(x) for x in vals[cols.index("Cycles 8/16/32")].split("/")]
    except (ValueError, IndexError):
        return None
    if len(cyc) != 3:
        return None
    period = rep["results"]["period"]
    power_mw = (rep["power"]["switching"] + rep["power"]["leakage"]) / 1000.0
    fom = (sum(cyc) * period) ** 2.3 * rep["area"]["total_area"] * power_mw * 1e-15
    return dict(cycles=cyc, fom=fom, power_mw=power_mw, row=vals[0])


# ------------------------------------------------------------------ assemble
def main():
    run = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RUN
    try:
        rep = reports.load(run)
    except reports.ReportError as e:
        die(str(e))
    rtl, defines = load_rtl(run)
    rf = rtl_facts(rtl, defines)

    lib_path = os.path.join(REPO, "docs", "synthesis-src", "lib_facts.json")
    lib_facts = json.loads(read(lib_path)) if os.path.exists(lib_path) else None
    n_neg = negative_tests()
    cells, cell_log, n_lib, plans = build_cells(lib_facts)
    areas = (lib_facts or {}).get("all_areas", {})
    paths = build_paths(rep, cells, areas)

    # ---- chip level
    top_name = rep["area"]["design"]
    pes = [h for h in rep["hier"] if h["inst"] != top_name]
    glue = next(h for h in rep["hier"] if h["inst"] == top_name)
    if len(pes) != rf["pe_count"]:
        die(f"defines.sv says {rf['pe_count']} PEs, the area report lists {len(pes)}")
    if len({(h["total"], h["comb"], h["seq"]) for h in pes}) != 1:
        die("the PEs do not all have the same area; the page assumes identical copies")
    pe_area = rep["pe_area"]
    if pe_area is None or abs(pe_area["total_area"] - pes[0]["total"]) > 0.01:
        die("pe_alone_area is missing or is not the PE that is in the chip")
    ph = {h["inst"]: h for h in rep["power_hier"]}
    pe_power = [ph[h["inst"]] for h in pes if h["inst"] in ph]
    if len(pe_power) != len(pes):
        die("power_report_hier does not list every PE")
    mems = []
    for h in rep["power_hier"]:
        m = re.fullmatch(r"array_DW(\d+)_NW(\d+)_AW(\d+)(?:_INITIALIZE_MEMORY\d+)?", h["design"])
        if m:
            mems.append(dict(inst=h["inst"], width=int(m.group(1)), words=int(m.group(2)), switching=h["switching"]))
    role = {"u_buffer/u_matrix_mem": ("MEM0", "matrix memory"), "u_buffer/u_vector_mem": ("MEM1", "vector memory"),
            "u_buffer/u_output_mem": ("MEM2", "output memory"), "u_instruction_memory/u_instruction_memory": ("IMEM", "instruction memory")}
    for m in mems:
        m["tag"], m["role"] = role.get(m["inst"], (m["inst"].split("/")[-1], "memory"))
    top_power = ph[top_name]
    chip = dict(
        run=rep["run"], period=rep["results"]["period"], qor=rep["qor"], area=rep["area"], power=rep["power"],
        pe=dict(count=len(pes), total=pes[0]["total"], comb=pes[0]["comb"], seq=pes[0]["seq"], pct=pes[0]["pct"],
                power=[dict(switching=p["switching"], internal=p["internal"], leakage=p["leakage"], total=p["total"], pct=p["pct"])
                       for p in sorted(pe_power, key=lambda p: int(re.search(r"\[(\d+)\]", p["inst"]).group(1)))],
                cells=pe_area["cells"], comb_cells=pe_area["comb_cells"], seq_cells=pe_area["seq_cells"]),
        glue=dict(comb=glue["comb"], seq=glue["seq"], total=glue["comb"] + glue["seq"],
                  cells=rep["qor"]["leaf_cells"] - len(pes) * pe_area["cells"],
                  power_rest=top_power["total"] - sum(p["total"] for p in pe_power) - sum(m["switching"] for m in mems)),
        mems=mems, top_power=top_power, fom=figure_of_merit(rep),
        worst=dict(arrival=paths[0]["arrival"], slack=paths[0]["slack"], met=paths[0]["met"]),
    )

    # ---- PE level
    start_short = paths[0]["start"]
    fmt = dict(rf)
    n_rows = rf["lat"] - 1
    fmt.update(lat_m1=n_rows, rows_txt=f"{n_rows} row" + ("" if n_rows == 1 else "s"),
               cycles_txt=f"{n_rows} cycle" + ("" if n_rows == 1 else "s"), period=f"{rep['results']['period']:g}", pe_seq_cells=f"{pe_area['seq_cells']:,}",
               start_short=html.escape(start_short))
    sections = []
    for sec in content.PE_SECTIONS:
        what = []
        for para in sec["what"]:
            what.append("TABLE" if para == "TABLE" else para.format(**fmt))
        sections.append(dict(id=sec["id"], title=sec["title"], short=sec["short"], stage=sec["stage"],
                             ff_expr=sec["ff"].format(**fmt), ff=rf["bits"].get(sec["id"], 0),
                             what=what, why=[p.format(**fmt) for p in sec["why"]],
                             snippets=[snippet(rtl, s) for s in sec["snippets"]]))
    blocks = {}
    for key, blk in content.CHIP_BLOCKS.items():
        blocks[key] = dict(title=blk["title"], what=[p.format(**fmt) for p in blk["what"]],
                           snippets=[snippet(rtl, s) for s in blk["snippets"]])
    pe = dict(area=pe_area, power=rep["pe_power"], sections=sections, mult_table=content.MULT_TABLE,
              lat=rf["lat"], rtl_ff=rf["rtl_ff"], bits=rf["bits"],
              alone=(dict(period=rep["pe_paths"][0]["period"], slack=rep["pe_paths"][0]["slack"], met=rep["pe_paths"][0]["met"])
                     if rep["pe_paths"] else None))

    on_path = []
    for g in paths[0]["gates"]:
        if g["known"] and g["kind"] not in on_path:
            on_path.append(g["kind"])
    first = [c for c in PATH_CELLS_FIRST if c in cells]
    cell_order = on_path + [c for c in first if c not in on_path] + [c for c in cells if c not in on_path and c not in first]
    data = dict(chip=chip, blocks=blocks, pe=pe, paths=paths, cells=cells, cell_order=cell_order, on_path=on_path,
                steps=content.STEPS, rtl=dict(pe_count=rf["pe_count"], in_bits=rf["in_bits"], defines=rf["defines"]),
                lib_source=(lib_facts or {}).get("source"), paths_source=rep["paths_source"],
                checks=dict(cells=len(cells), cases=sum(len(c["states"]) for c in cells.values()), negative=n_neg, liberty=n_lib))

    # ---- the whole-chip map (needs Yosys; the page is built without it otherwise)
    chip_map, map_note = None, "no netlist/top.mapped.v in the run folder and no yosys on PATH: the whole-chip map is left out"
    names = sorted(plans)
    regs = set()
    for lines in rtl.values():
        for line in lines:
            for m in re.finditer(r"(\w+)\s*(?:\[[^\]]*\])?\s*<=|\{([^}]*)\}\s*<=", line.split("//")[0]):
                regs.update([m.group(1)] if m.group(1) else re.findall(r"\w+", m.group(2)))
    try:
        lib_obj = cells_mod.library()
        tiles, tile_h = sticks.tiles(lib_obj, plans, names)
        expect = dict(pe_cells=pe_area["cells"], pe_ff=pe_area["seq_cells"], leaf_cells=rep["qor"]["leaf_cells"],
                      seq_cells=rep["qor"]["seq_cells"], bufinv_cells=rep["qor"]["bufinv_cells"], n_pe=rf["pe_count"], pe_area=pe_area["total_area"],
                      total_area=rep["area"]["total_area"])
        worst = [(g["inst"], g["cell"]) for g in paths[0]["gates"]]
        chip_map = netlist_mod.build(run, lib_obj, {n: tiles[n]["w"] for n in names}, regs, expect=expect,
                                     areas=areas or None, worst_path=worst)
    except (netlist_mod.NetlistError, sticks.StickError) as e:
        die(str(e))
    if chip_map:
        n_inst = len(chip_map["glue"]["insts"])
        if n_inst != rf["pe_count"]:
            die(f"the map's netlist has {n_inst} PEs, defines.sv says {rf['pe_count']}")
        used = {t["cell"] for t in chip_map["types"]}
        chip_map.update(tiles={n: tiles[n] for n in used}, H=tile_h,
                        total_cells=n_inst * len(chip_map["pe"]["t"]) + len(chip_map["glue"]["t"]),
                        total_transistors=n_inst * chip_map["pe"]["transistors"] + chip_map["glue"]["transistors"],
                        rtl_ff=rf["rtl_ff"], dc_pe_cells=pe_area["cells"], dc_pe_ff=pe_area["seq_cells"],
                        has_areas=bool(areas))
        if chip_map["source"] == "dc":
            map_note = ("whole-chip map: the Design Compiler netlist of this run, "
                        f"{chip_map['total_cells']:,} gates drawn, {chip_map['total_transistors']:,} transistors as drawn\n"
                        + "\n".join(f"  cross-check {c['what']:11s} reports {c['expected']!s:>14}   netlist {c['found']!s:>14}" for c in chip_map["checks"])
                        + ("" if areas else "\n  area cross-check skipped: no library areas (docs/synthesis-src/lib_facts.json)")
                        + (f"\n  simulated against a Yosys netlist of the same RTL: {chip_map['equiv']['cycles']} cycles, "
                           f"{chip_map['equiv']['bits']:,} output bits, all equal; a deliberately wrong cell function was noticed"
                           if chip_map.get("equiv") else "\n  simulation against Yosys skipped: yosys not on PATH"))
        else:
            y = chip_map["yosys"]
            map_note = (f"whole-chip map: no netlist/top.mapped.v in the run folder, so Yosys {y['version']}: {chip_map['total_cells']:,} cells, "
                        f"{chip_map['total_transistors']:,} transistors; one PE has {y['pe_cells']:,} cells and "
                        f"{y['pe_ff']} flip-flops (the RTL declares {rf['rtl_ff']}); "
                        f"{y['checked']} gate types compared with Yosys's own definitions")
    data["map"] = chip_map

    body = read(os.path.join(HERE, "body.html"))
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    fills = {
        "run": html.escape(rep["run"]), "pe_count": str(rf["pe_count"]), "period": f"{rep['results']['period']:g}",
        "cells_checked": str(len(cells)), "lat": str(rf["lat"]),
    }
    for marker, text in (("/*STYLE*/", read(os.path.join(HERE, "style.css"))), ("/*DATA*/", "window.CHIP = " + blob + ";"),
                         ("/*APP*/", read(os.path.join(HERE, "app.js"))), ("/*MAP*/", read(os.path.join(HERE, "map.js")))):
        if body.count(marker) != 1:
            die(f"marker {marker} must appear exactly once in body.html")
        body = body.replace(marker, text)
    for k, v in fills.items():
        body = body.replace("{{" + k + "}}", v)
    left = re.findall(r"/\*(?:STYLE|DATA|APP|MAP)\*/|\{\{\w+\}\}|\bTODO\b|\bFIXME\b|lorem ipsum", body, flags=re.I)
    if left:
        die(f"leftover markers in the page: {sorted(set(left))}")
    # offline and anonymous: no link to anything outside the file, no login name from the report headers
    net = re.findall(r"""(?:src|href)\s*=\s*["'](?:https?:)?//[^"']+|url\(\s*["']?(?:https?:)?//|@import|fetch\(|XMLHttpRequest""", body)
    if net:
        die(f"the page would make network requests: {sorted(set(net))[:5]}")
    if re.search(r"/home/users/|/Users/", body):
        die("the page contains a home-directory path")
    out = os.path.join(REPO, "docs", "chip-explorer.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(body)

    print(f"run: {rep['run']}  ({rf['pe_count']} PEs, {rep['results']['period']:g} ns, "
          f"slack {paths[0]['slack']:+.4f} ns, {rep['area']['total_area']:,.0f} um2)")
    print(f"cells: {len(cells)} checked at switch level, stick diagrams read back and compared with the netlist")
    print("\n".join(cell_log))
    print(f"self-tests: {n_neg} deliberately broken cells/drawings rejected")
    print(f"library functions compared with the Liberty facts: {n_lib} outputs" if lib_facts else "library facts not found: cell areas omitted")
    print(f"paths: {len(paths)} distinct in {rep['paths_source']}; worst has {len(paths[0]['gates'])} cells, "
          f"cells without a drawing: {sorted({g['cell'] for p in paths for g in p['gates'] if not g['known']}) or 'none'}")
    print(map_note)
    print(f"wrote {out} ({len(body):,} bytes)")


if __name__ == "__main__":
    main()
