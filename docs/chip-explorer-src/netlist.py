"""The gate-level netlist of the whole chip, for the whole-chip stick-diagram map.

Two sources, in this order:

1. <run folder>/netlist/top.mapped.v, the netlist Design Compiler wrote for the run whose reports
   the page shows. This is the real thing: the gates and the wiring behind the reported numbers.
   It is read with vlog.py and cross-checked against the reports (cell counts, flip-flop counts,
   total cell area, the cells on the reported critical path).
2. If that file is not there: a second, local synthesis of the SAME RTL with the open-source tool
   Yosys, onto twelve simple gate types that are exactly cells of cells.py:

    $_NOT_ INV      $_NAND_ NAND2    $_NOR_ NOR2     $_XOR_ XOR2     $_XNOR_ XNOR2   $_MUX_ MUX2
    $_AOI3_ AOI21   $_OAI3_ OAI21    $_AOI4_ AOI22   $_OAI4_ OAI22   $_DFF_P_ DFF    $_DFF_PN0_ DFFR

   That is a correct gate-level implementation of the design, but NOT the netlist behind the
   area, power and timing numbers. The page says which of the two it is showing.

When both are available they are also played against each other: the same random inputs are fed
to one PE of each netlist, cycle by cycle, using the cell functions of cells.py for the Design
Compiler netlist and Yosys's own gate definitions for the other, and the outputs must agree. That
checks the reading of the netlist (pin names, bus order) and every cell function it uses.

Checks (the build stops if one fails):
  * each Yosys gate type's own definition (Yosys's simcells.v) equals the logic function of the
    cell it is drawn as, for every input combination, with the pin mapping used here
  * every cell of the netlist is one of those twelve types (nothing is dropped or approximated)
  * the flip-flops Yosys built for one PE equal the flip-flop bits counted from the RTL
Needs `yosys` on PATH. Without it this module returns None and the page is built without the map.
"""
import itertools
import json
import os
import re
import shutil
import subprocess
import tempfile

# Yosys gate -> (our cell, {yosys pin: our pin}, yosys output pin, our output pin)
GATES = {
    "$_NOT_": ("INV", {"A": "A"}, "Y", "ZN"),
    "$_NAND_": ("NAND2", {"A": "A1", "B": "A2"}, "Y", "ZN"),
    "$_NOR_": ("NOR2", {"A": "A1", "B": "A2"}, "Y", "ZN"),
    "$_XOR_": ("XOR2", {"A": "A", "B": "B"}, "Y", "Z"),
    "$_XNOR_": ("XNOR2", {"A": "A", "B": "B"}, "Y", "ZN"),
    "$_MUX_": ("MUX2", {"A": "A", "B": "B", "S": "S"}, "Y", "Z"),
    "$_AOI3_": ("AOI21", {"A": "B1", "B": "B2", "C": "A"}, "Y", "ZN"),
    "$_OAI3_": ("OAI21", {"A": "B1", "B": "B2", "C": "A"}, "Y", "ZN"),
    "$_AOI4_": ("AOI22", {"A": "A1", "B": "A2", "C": "B1", "D": "B2"}, "Y", "ZN"),
    "$_OAI4_": ("OAI22", {"A": "A1", "B": "A2", "C": "B1", "D": "B2"}, "Y", "ZN"),
    "$_DFF_P_": ("DFF", {"D": "D", "C": "CK"}, "Q", "Q"),
    "$_DFF_PN0_": ("DFFR", {"D": "D", "C": "CK", "R": "RN"}, "Q", "Q"),
}
ORDER = list(GATES)
ABC_GATES = "NAND,NOR,XOR,XNOR,MUX,AOI3,OAI3,AOI4,OAI4"

# The memories are black boxes here too, as in the course's synthesis. "keep" stops Yosys from
# deleting the output memory (nothing reads it) and, with it, everything that only feeds it.
ARRAY_STUB = """(* blackbox, keep *)
module array #(parameter DW=32, parameter NW=32, parameter AW=$clog2(NW), parameter INITIALIZE_MEMORY=0)
  (input clk, input cen, input [DW-1:0] wen, input gwen, input [AW-1:0] a, input [DW-1:0] d, output [DW-1:0] q);
endmodule
"""


class NetlistError(Exception):
    pass


def _yosys_fn(expr):
    """A simcells.v right-hand side such as '~((A & B) | C)' or 'S ? B : A' as a Python function."""
    m = re.fullmatch(r"\s*(\w+)\s*\?\s*(\w+)\s*:\s*(\w+)\s*", expr)
    if m:
        s, b, a = m.groups()
        return lambda **p: p[b] if p[s] else p[a]
    py = expr.replace("~", " not ").replace("&", " and ").replace("|", " or ").replace("^", " != ")
    code = compile(py.strip(), "<simcells>", "eval")
    return lambda **p: bool(eval(code, {"__builtins__": {}}, {k: bool(v) for k, v in p.items()}))


def check_gate_mapping(lib, datdir):
    """Compare Yosys's definition of each gate with the cell it will be drawn as."""
    text = open(os.path.join(datdir, "simcells.v"), encoding="utf-8").read()
    n = 0
    for ytype, (ours, pins, _, out) in GATES.items():
        m = re.search(r"module \\" + re.escape(ytype) + r" \(([^)]*)\);(.*?)endmodule", text, re.S)
        if not m:
            raise NetlistError(f"{ytype} is not in Yosys's simcells.v")
        body = m.group(2)
        cell = lib[ours]
        if cell.fn is None:
            want = ["posedge C", "Q <= D"] + (["negedge R", "R == 0", "Q <= 0"] if "R" in pins else [])
            if any(w not in body for w in want) or ("R" not in pins and "R" in m.group(1).split(", ")):
                raise NetlistError(f"{ytype}: Yosys's flip-flop is not the one drawn as {ours}")
            n += 1
            continue
        rhs = re.search(r"assign Y = (.*?);", body)
        if not rhs:
            raise NetlistError(f"{ytype}: no assign in simcells.v")
        f = _yosys_fn(rhs.group(1))
        names = sorted(pins)
        for bits in itertools.product((0, 1), repeat=len(names)):
            yv = dict(zip(names, bits))
            if bool(f(**yv)) != bool(cell.fn(**{pins[k]: v for k, v in yv.items()})[out]):
                raise NetlistError(f"{ytype} is not {ours} at {yv}")
        n += 1
    return n


def synthesize(run):
    """Run Yosys on the run folder's RTL. Returns (json netlist, yosys version) or None if Yosys is missing."""
    if not shutil.which("yosys"):
        return None
    logical = os.path.join(run, "logical")
    files = [os.path.join(run, "defines.sv")] + [os.path.join(logical, f) for f in
             ("buffer.sv", "controller.sv", "instruction_memory.sv", "processing_element.sv", "top.sv")]
    with tempfile.TemporaryDirectory() as tmp:
        stub = os.path.join(tmp, "array_stub.sv")
        with open(stub, "w") as f:
            f.write(ARRAY_STUB)
        out = os.path.join(tmp, "top.json")
        script = "\n".join([
            f"read_verilog -sv -I{run} " + " ".join([files[0], stub] + files[1:]),
            "hierarchy -top top",
            "setattr -mod -set keep_hierarchy 1 *processing_element*",
            "synth -top top -flatten",
            "dfflegalize -cell $_DFF_P_ x -cell $_DFF_PN0_ x",
            f"abc -g {ABC_GATES}",
            "opt_clean -purge",
            f"write_json {out}",
        ])
        spath = os.path.join(tmp, "map.ys")
        with open(spath, "w") as f:
            f.write(script + "\n")
        r = subprocess.run(["yosys", "-q", "-s", spath], capture_output=True, text=True, cwd=tmp)
        if r.returncode != 0 or not os.path.exists(out):
            raise NetlistError("Yosys failed: " + (r.stderr or r.stdout)[-600:])
        with open(out, encoding="utf-8") as f:
            data = json.load(f)
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout
    m = re.search(r"Yosys ([\d.]+)", ver)
    datdir = subprocess.run(["yosys-config", "--datdir"], capture_output=True, text=True).stdout.strip()
    return data, (m.group(1) if m else "?"), datdir


def _natural(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


class Block:
    """One module's gates in a common form, whatever tool wrote them.
    gates: dict(cell, drive, name, ins, outs); ins/outs are net numbers in the order of the cell's
    inputs/outputs in cells.py; -1 is constant 0, -2 constant 1, -3 not connected."""

    def __init__(self, gates, netnames, n_nets, ports, others):
        self.gates, self.netnames, self.n_nets, self.ports, self.others = gates, netnames, n_nets, ports, others


def _yosys_block(mod, sub_names, regs):
    ids = {}

    def net(b):
        if isinstance(b, str):
            return -2 if b == "1" else -1
        return ids.setdefault(b, len(ids))

    gates, others = [], []
    for name in sorted(mod["cells"]):
        c = mod["cells"][name]
        if c["type"] in GATES:
            ours, pins, yout, _ = GATES[c["type"]]
            conn = c["connections"]
            if sorted(conn) != sorted(list(pins) + [yout]) or any(len(v) != 1 for v in conn.values()):
                raise NetlistError(f"{c['type']} with unexpected pins {sorted(conn)}")
            back = {v: k for k, v in pins.items()}
            gates.append(dict(cell=ours, drive=None, name=None, ytype=c["type"],
                              ins=[net(conn[back[p]][0]) for p in _LIB[ours].inputs],
                              outs=[net(conn[yout][0])] + [-3] * (len(_LIB[ours].outputs) - 1)))
        elif c["type"] in sub_names:
            others.append(dict(type=c["type"], name=name))
        else:
            raise NetlistError(f"cell type {c['type']} is not one of the twelve gates")
    cands = {}
    for nm, info in mod["netnames"].items():
        if info.get("hide_name"):
            continue
        bits = info["bits"]
        for k, b in enumerate(bits):
            if not isinstance(b, str) and b in ids:
                cands.setdefault(ids[b], []).append((nm, nm + (f"[{k}]" if len(bits) > 1 else "")))
    # a net can have several names (a register and the wire it is assigned to); prefer the register's
    names = [""] * len(ids)
    for n, cs in cands.items():
        cs.sort(key=lambda c: (c[0].split(".")[-1] not in regs, len(c[1]), c[1]))
        names[n] = cs[0][1]
    ports = {p: [net(b) for b in reversed(info["bits"])] for p, info in mod["ports"].items()}    # most significant first
    return Block(gates, names, len(ids), ports, others)


def _dc_block(mod, sub_names):
    """A module of the Design Compiler netlist. Cell types are NAME_Xn; NAME must be a cell of
    cells.py with exactly the pins the netlist uses."""
    alias = {}
    for lhs, rhs in mod.assigns:
        for a, b in zip(lhs, rhs):
            alias[a] = b
    ids, names = {}, []

    def net(bit):
        seen = set()
        while bit in alias and bit not in seen:
            seen.add(bit)
            bit = alias[bit]
        if bit in ("0", "1"):
            return -1 if bit == "0" else -2
        if bit not in ids:
            ids[bit] = len(ids)
            names.append(bit)
        return ids[bit]

    gates, others = [], []
    for ctype, iname, conn in mod.cells:
        if ctype in sub_names:
            others.append(dict(type=ctype, name=iname))
            continue
        m = re.fullmatch(r"([A-Z][A-Z0-9]*?)_X(\d+)", ctype)
        if not m or m.group(1) not in _LIB:
            raise NetlistError(f"no cell definition for {ctype} (instance {iname})")
        cell = _LIB[m.group(1)]
        extra = set(conn) - set(cell.inputs) - set(cell.outputs)
        missing = [p for p in cell.inputs if not conn.get(p)]
        if extra or missing or any(len(b) > 1 for b in conn.values()):
            raise NetlistError(f"{ctype} {iname}: pins do not match the cell definition (extra {sorted(extra)}, missing {missing})")
        gates.append(dict(cell=cell.name, drive=int(m.group(2)), name=iname, ctype=ctype,
                          ins=[net(conn[p][0]) for p in cell.inputs],
                          outs=[net(conn[p][0]) if conn.get(p) else -3 for p in cell.outputs]))
    ports = {p: [net(b) for b in bits] for p, bits in mod.ports}
    return Block(gates, names, len(ids), ports, others)


def _arrange(blk):
    """Order the gates for drawing: flip-flops first (kept together by the hierarchy name the tool
    left on them, then by name), then the logic in order of depth (how many gates a signal has
    passed since a flip-flop or an input), and inside one depth next to the gates that feed them."""
    gates = blk.gates
    is_ff = [_LIB[g["cell"]].fn is None for g in gates]
    driver = {}
    for k, g in enumerate(gates):
        for n in g["outs"]:
            if n >= 0:
                if n in driver:
                    raise NetlistError("a net is driven by two cells")
                driver[n] = k
    depth = [0 if f else None for f in is_ff]
    for k0 in range(len(gates)):
        stack = [k0]
        while stack:
            j = stack[-1]
            if depth[j] is not None:
                stack.pop()
                continue
            need = [driver[n] for n in gates[j]["ins"] if n in driver and depth[driver[n]] is None]
            if need:
                if len(stack) > len(gates):
                    raise NetlistError("combinational loop in the netlist")
                stack.extend(need)
                continue
            depth[j] = 1 + max([depth[driver[n]] for n in gates[j]["ins"] if n in driver] or [0])
            stack.pop()

    def ff_key(k):
        g = gates[k]
        if g["name"]:
            grp = g["name"].split("/")[0] if "/" in g["name"] else "~"
            return (grp, _natural(g["name"]))
        return ("", _natural(blk.netnames[g["outs"][0]] or "~"))

    ffs = sorted((k for k in range(len(gates)) if is_ff[k]), key=ff_key)
    pos = {k: i for i, k in enumerate(ffs)}
    order = list(ffs)
    by_depth = {}
    for k in range(len(gates)):
        if not is_ff[k]:
            by_depth.setdefault(depth[k], []).append(k)
    for lv in sorted(by_depth):
        def key(k):
            src = [pos[driver[n]] for n in gates[k]["ins"] if n in driver and driver[n] in pos]
            return (sum(src) / len(src) if src else -1, k)
        for k in sorted(by_depth[lv], key=key):
            pos[k] = len(order)
            order.append(k)
    return order, max(depth or [0]), len(ffs), depth


# ------------------------------------------------------------------ playing two netlists against each other
class _Sim:
    """Cycle-by-cycle simulation of one module with ideal gates. Flip-flops take D at each clock
    tick; an active-low reset or set pin overrides at once, as in the cells."""

    def __init__(self, blk):
        n = blk.n_nets
        self.zero, self.one, self.nc = n, n + 1, n + 2
        fix = lambda x: x if x >= 0 else {-1: self.zero, -2: self.one, -3: self.nc}[x]
        self.v = [0] * (n + 3)
        self.v[self.one] = 1
        self.ports = {p: [fix(b) for b in bits] for p, bits in blk.ports.items()}
        order, _, _, depth = _arrange(blk)
        self.comb, self.ffs, tables = [], [], {}
        for k in sorted((k for k in range(len(blk.gates)) if _LIB[blk.gates[k]["cell"]].fn is not None), key=lambda k: depth[k]):
            g = blk.gates[k]
            cell = _LIB[g["cell"]]
            if cell.name not in tables:
                tab = []
                for idx in range(1 << len(cell.inputs)):
                    r = cell.fn(**{p: (idx >> i) & 1 for i, p in enumerate(cell.inputs)})
                    tab.append(tuple(int(bool(r[o])) for o in cell.outputs))
                tables[cell.name] = tab
            self.comb.append((tables[cell.name], tuple(fix(x) for x in g["ins"]), tuple(fix(x) for x in g["outs"])))
        for g in blk.gates:
            cell = _LIB[g["cell"]]
            if cell.fn is None:
                pin = dict(zip(cell.inputs, g["ins"]))
                outs = dict(zip(cell.outputs, g["outs"]))
                self.ffs.append([fix(pin["D"]), fix(pin["RN"]) if "RN" in pin else -1, fix(pin["SN"]) if "SN" in pin else -1,
                                 fix(outs["Q"]), fix(outs.get("QN", -3)), 0])

    def settle(self):
        v = self.v
        for _ in range(4):
            for f in self.ffs:
                v[f[3]] = f[5]
                v[f[4]] = 1 - f[5]
            for tab, ins, outs in self.comb:
                idx = 0
                for i, n in enumerate(ins):
                    idx |= v[n] << i
                r = tab[idx]
                for o, n in enumerate(outs):
                    v[n] = r[o]
            changed = False
            for f in self.ffs:
                want = 0 if (f[1] >= 0 and v[f[1]] == 0) else 1 if (f[2] >= 0 and v[f[2]] == 0) else f[5]
                if want != f[5]:
                    f[5], changed = want, True
            if not changed:
                return
        raise NetlistError("the asynchronous resets do not settle")

    def tick(self):
        v = self.v
        for f in self.ffs:
            if not ((f[1] >= 0 and v[f[1]] == 0) or (f[2] >= 0 and v[f[2]] == 0)):
                f[5] = v[f[0]]


def equivalent(a, b, cycles=160, seed=271):
    """Feed the same pseudo-random inputs to two netlists of the PE and compare the output port
    every cycle (after the pipeline has been flushed following a reset). Returns the number of
    output bits compared; raises NetlistError at the first difference."""
    import random
    rnd = random.Random(seed)
    sa, sb = _Sim(a), _Sim(b)
    ins = [p for p in sa.ports if p not in ("clk", "vector_output")]
    if set(sa.ports) != set(sb.ports) or any(len(sa.ports[p]) != len(sb.ports[p]) for p in sa.ports):
        raise NetlistError("the two netlists do not have the same ports")
    for s in (sa, sb):                      # different, arbitrary starting charge in the two
        for f in s.ffs:
            f[5] = rnd.getrandbits(1)
    insts = [0b000000000, 0b000000001, 0b000000010, 0b000000011, 0b000000100]       # MAC, NOP, OUT, PASS, CLR (opcode 0)
    compared = 0
    for cyc in range(cycles):
        reset = cyc < 6 or 80 <= cyc < 83
        vals = {}
        for p in ins:
            w = len(sa.ports[p])
            if p == "rst_n":
                x = 0 if reset else 1
            elif w == 9:                    # an instruction: opcode[2] mode[2] value[5]
                kind = rnd.random()
                base = rnd.choice(insts) if kind < 0.6 else (1 << 7) | rnd.getrandbits(5) if kind < 0.85 else rnd.getrandbits(9)
                x = (base & 0b110011111) | (rnd.choice((0, 0, 1, 1, 2, 2, 3)) << 5)
            elif w == 1:
                x = int(rnd.random() < 0.85)
            else:
                x = rnd.getrandbits(w) if rnd.random() < 0.8 else rnd.choice((0, (1 << w) - 1, 1 << (w - 1), 0x7F7F7F7F & ((1 << w) - 1)))
            vals[p] = x
        outs = []
        for s in (sa, sb):
            for p, x in vals.items():
                bits = s.ports[p]
                for i, n in enumerate(bits):
                    s.v[n] = (x >> (len(bits) - 1 - i)) & 1
            s.settle()
            outs.append([s.v[n] for n in s.ports["vector_output"]])
            s.tick()
        if cyc >= 14 and not (80 <= cyc < 92):
            if outs[0] != outs[1]:
                raise NetlistError(f"the two netlists disagree on vector_output in cycle {cyc}")
            compared += len(outs[0])
    return compared


# ------------------------------------------------------------------ the data the map needs
_LIB = {}


def _pack(blk, tile_width, types, path=None, regs_rtl=()):
    order, max_depth, n_ff, _ = _arrange(blk)
    gates = [blk.gates[k] for k in order]
    t, c, counts = [], [], {}
    for g in gates:
        label = g["cell"] + (f"_X{g['drive']}" if g["drive"] else "")
        if label not in types:
            types[label] = len(types)
        t.append(types[label])
        c += g["ins"] + g["outs"]
        counts[label] = counts.get(label, 0) + 1
    names = [g["name"] for g in gates] if gates and gates[0]["name"] else None
    # things a reader can look for
    groups, regs = {}, {}
    for k, g in enumerate(gates):
        nm = g["name"] or ""
        if "/" in nm:
            groups.setdefault(nm.split("/")[0], []).append(k)
        if _LIB[g["cell"]].fn is None:
            m = re.fullmatch(r"(.*?)_reg(\[.*)?", nm)
            qn = [blk.netnames[n] for n in g["outs"] if n >= 0 and blk.netnames[n] and not re.fullmatch(r"n\d+", blk.netnames[n])]
            base = m.group(1) if m else (re.sub(r"(\[\d+\])+$", "", qn[0]) if qn else None)
            if base and (m or nm == "" or base.split("/")[-1].split(".")[-1] in regs_rtl or base in blk.ports):
                regs.setdefault(base, []).append(k)
    out = dict(t=t, c=c, n_nets=blk.n_nets, n_ff=n_ff, depth=max_depth, counts=counts, names=names, nets=blk.netnames,
               width=sum(tile_width[g["cell"]] for g in gates),
               transistors=sum(len(_LIB[g["cell"]].trans) for g in gates),
               groups=groups, regs=regs)
    if path and names:
        where = {n: k for k, n in enumerate(names)}
        out["path"] = [where.get(n, -1) for n in path]
    return out


def read_dc(run):
    path = os.path.join(run, "netlist", "top.mapped.v")
    if not os.path.exists(path):
        return None
    import vlog
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        return vlog.read(text)
    except vlog.VerilogError as e:
        raise NetlistError("netlist/top.mapped.v: " + str(e))


def build(run, lib, tile_width, regs=(), expect=None, areas=None, worst_path=None):
    """Everything the map needs. Prefers the Design Compiler netlist of the run; falls back to Yosys;
    returns None if neither is available.
    expect: numbers from the run's reports that the Design Compiler netlist must reproduce.
    areas: {cell name with drive: area} from the library facts, for the area cross-check.
    worst_path: [(instance name inside a PE, cell type)] from the timing report."""
    _LIB.clear()
    _LIB.update(lib)
    out, types, log = {}, {}, []
    dc = read_dc(run)
    yres = synthesize(run)
    yblocks = None
    if yres is not None:
        ydata, version, datdir = yres
        n_checked = check_gate_mapping(lib, datdir)
        ymods = ydata["modules"]
        ype = next((m for m in ymods if "processing_element" in m), None)
        if ype is None or "top" not in ymods:
            raise NetlistError("top or processing_element missing from the Yosys netlist")
        ysub = {ype} | {m for m in ymods if "array" in m}
        yblocks = dict(pe=_yosys_block(ymods[ype], ysub, set(regs)), glue=_yosys_block(ymods["top"], ysub, set(regs)), pe_name=ype)
        out["yosys"] = dict(version=version, checked=n_checked, pe_cells=len(yblocks["pe"].gates),
                            pe_ff=sum(1 for g in yblocks["pe"].gates if lib[g["cell"]].fn is None))
    if dc is not None:
        pe_name = next((m for m in dc if m.startswith("processing_element")), None)
        if pe_name is None or "top" not in dc:
            raise NetlistError("top or processing_element missing from netlist/top.mapped.v")
        sub = {pe_name} | {m for m in dc if m.startswith("array")}
        pe, glue = _dc_block(dc[pe_name], sub), _dc_block(dc["top"], sub)
        n_pe = sum(1 for o in glue.others if o["type"] == pe_name)
        n_mem = sum(1 for o in glue.others if o["type"] != pe_name)
        seq = lambda blk: sum(1 for g in blk.gates if lib[g["cell"]].fn is None)
        bufinv = lambda blk: sum(1 for g in blk.gates if g["cell"] in ("INV", "BUF", "CLKBUF"))
        found = dict(pe_cells=len(pe.gates), pe_ff=seq(pe), leaf_cells=n_pe * len(pe.gates) + len(glue.gates) + n_mem,
                     seq_cells=n_pe * seq(pe) + seq(glue), bufinv_cells=n_pe * bufinv(pe) + bufinv(glue), n_pe=n_pe)
        if areas:
            a = lambda blk: sum(areas[g["ctype"]] for g in blk.gates)
            missing = sorted({g["ctype"] for b in (pe, glue) for g in b.gates if g["ctype"] not in areas})
            if missing:
                raise NetlistError(f"no library area for {missing}")
            found.update(pe_area=a(pe), total_area=n_pe * a(pe) + a(glue))
        checks = []
        for key, tol in (("pe_cells", 0), ("pe_ff", 0), ("leaf_cells", 0), ("seq_cells", 0), ("bufinv_cells", 0), ("n_pe", 0), ("pe_area", 0.01), ("total_area", 0.05)):
            if expect is None or key not in expect or key not in found:
                continue
            checks.append(dict(what=key, expected=expect[key], found=round(found[key], 3) if isinstance(found[key], float) else found[key]))
            if abs(found[key] - expect[key]) > tol:
                raise NetlistError(f"the netlist does not match the reports: {key} is {found[key]} in the netlist, {expect[key]} in the reports")
        if worst_path:
            by_name = {g["name"]: g["ctype"] for g in pe.gates}
            for inst, ctype in worst_path:
                if by_name.get(inst) != ctype:
                    raise NetlistError(f"critical path cell {inst} ({ctype}) is {by_name.get(inst)} in the netlist")
            checks.append(dict(what="path_cells", expected=len(worst_path), found=len(worst_path)))
        if yblocks is not None:
            bits = equivalent(pe, yblocks["pe"])
            # the comparison must be able to fail: read every XNOR2 as an XOR2 and it has to notice
            import copy
            good = _LIB["XNOR2"]
            bad = copy.copy(good)
            bad.fn = lambda A, B: {"ZN": A != B}
            _LIB["XNOR2"] = bad
            try:
                equivalent(pe, yblocks["pe"], cycles=60)
                raise NetlistError("self-test: the netlist comparison did not notice a wrong cell function")
            except NetlistError as e:
                if "self-test" in str(e):
                    raise
            finally:
                _LIB["XNOR2"] = good
            out["equiv"] = dict(bits=bits, cycles=bits // len(pe.ports["vector_output"]))
        out.update(source="dc", checks=checks, found=found)
        blocks, mem_names = (pe, glue), [o["name"] for o in glue.others if o["type"] != pe_name]
        insts = [o["name"] for o in glue.others if o["type"] == pe_name]
    elif yblocks is not None:
        out["source"] = "yosys"
        blocks = (yblocks["pe"], yblocks["glue"])
        insts = [o["name"] for o in blocks[1].others if o["type"] == yblocks["pe_name"]]
        mem_names = [o["name"] for o in blocks[1].others if o["type"] != yblocks["pe_name"]]
    else:
        return None
    out["pe"] = _pack(blocks[0], tile_width, types, path=[p[0] for p in worst_path] if worst_path else None, regs_rtl=set(regs))
    out["glue"] = _pack(blocks[1], tile_width, types, regs_rtl=set(regs))
    out["glue"]["insts"], out["glue"]["mems"] = insts, sorted(mem_names)
    out["types"] = []
    for label, _ in sorted(types.items(), key=lambda kv: kv[1]):
        cell = lib[label.split("_X")[0]]
        out["types"].append(dict(label=label, cell=cell.name, ins=cell.inputs, outs=cell.outputs))
    return out
