"""Transistor schematics and logic symbols as inline SVG.

The schematic is drawn from the same expanded series/parallel trees that cells.py evaluates and
sticks.py lays out, so the three views cannot disagree about which transistors exist. Symbols
follow EE271 Lecture 2 ("Transistors and Gates", slides 22 to 26): pull-up network of PMOS between
Vdd and the output, pull-down network of NMOS between the output and ground, a bubble on a PMOS gate.
Stdlib only.
"""
from cells import VDD, GND

LEAF_W, LEAF_H, BUS = 62, 44, 9
TERM = 12            # the wire of a network sits this far right of the middle of its box (labels are on the left)


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _pretty(net):
    return "Vdd" if net == VDD else net


def _size(tree):
    if tree["type"] == "T":
        return LEAF_W, LEAF_H
    sizes = [_size(k) for k in tree["kids"]]
    if tree["type"] == "S":
        return max(w for w, _ in sizes), sum(h for _, h in sizes)
    return sum(w for w, _ in sizes), max(h for _, h in sizes) + 2 * BUS


def _wire(o, x1, y1, x2, y2, net):
    if (x1, y1) != (x2, y2):
        o.append(f'<line class="w" data-net="{_esc(net)}" x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}"/>')


def _draw(tree, x, y, w, h, o, auto):
    """Draw `tree` in the box (x, y, w, h). Its two terminals are at (x + w/2 + TERM, y) and
    (x + w/2 + TERM, y + h)."""
    tx = x + w / 2.0 + TERM
    if tree["type"] == "T":
        t = tree["t"]
        cy = y + h / 2.0
        _wire(o, tx, y, tx, cy - 8, tree["top"])
        _wire(o, tx, cy + 8, tx, y + h, tree["bot"])
        kind = "PMOS" if t.kind == "p" else "NMOS"
        o.append(f'<g class="tr" data-t="{t.name}" data-kind="{t.kind}">'
                 f'<title>{t.name}: {kind}, gate {_esc(t.gate)}, between {_esc(_pretty(t.a))} and {_esc(_pretty(t.b))}</title>'
                 f'<rect class="hit" x="{tx - 20:g}" y="{cy - 12:g}" width="26" height="24" rx="4"/>'
                 f'<path class="ch" d="M{tx:g} {cy - 8:g}H{tx - 9:g}V{cy + 8:g}H{tx:g}"/>'
                 f'<line class="gp" x1="{tx - 13:g}" y1="{cy - 8:g}" x2="{tx - 13:g}" y2="{cy + 8:g}"/>')
        if t.kind == "p":
            o.append(f'<circle class="bub" cx="{tx - 16.5:g}" cy="{cy:g}" r="3"/>'
                     f'<line class="gl" data-net="{_esc(t.gate)}" x1="{tx - 19.5:g}" y1="{cy:g}" x2="{tx - 26:g}" y2="{cy:g}"/>')
        else:
            o.append(f'<line class="gl" data-net="{_esc(t.gate)}" x1="{tx - 13:g}" y1="{cy:g}" x2="{tx - 26:g}" y2="{cy:g}"/>')
        o.append(f'<text class="gt" data-net="{_esc(t.gate)}" x="{tx - 29:g}" y="{cy + 3.5:g}" text-anchor="end">{_esc(t.gate)}</text></g>')
        return
    sizes = [_size(k) for k in tree["kids"]]
    if tree["type"] == "S":
        cy = y
        for i, (k, (kw, kh)) in enumerate(zip(tree["kids"], sizes)):
            _draw(k, x + (w - kw) / 2.0, cy, kw, kh, o, auto)
            cy += kh
            if i < len(sizes) - 1 and k["bot"] in auto:
                o.append(f'<text class="nn" data-net="{_esc(k["bot"])}" x="{tx + 5:g}" y="{cy + 3:g}">{_esc(k["bot"])}</text>')
        _wire(o, tx, cy, tx, y + h, tree["bot"])
        return
    # parallel: a bus on top, a bus underneath
    cx, terms = x, []
    for k, (kw, kh) in zip(tree["kids"], sizes):
        _draw(k, cx, y + BUS, kw, kh, o, auto)
        kt = cx + kw / 2.0 + TERM
        _wire(o, kt, y + BUS + kh, kt, y + h - BUS, tree["bot"])
        terms.append(kt)
        cx += kw
    lo, hi = min(terms + [tx]), max(terms + [tx])
    _wire(o, lo, y + BUS, hi, y + BUS, tree["top"])
    _wire(o, lo, y + h - BUS, hi, y + h - BUS, tree["bot"])
    _wire(o, tx, y, tx, y + BUS, tree["top"])
    _wire(o, tx, y + h - BUS, tx, y + h, tree["bot"])


def schematic_svg(cell):
    auto = {n for n in cell.nets if n.startswith("n") and n[1:].isdigit()}
    gates = [s for s in cell.stages if s["kind"] == "gate"]
    pu_h = max(_size(s["pu"])[1] for s in gates)
    pd_h = max(_size(s["pd"])[1] for s in gates)
    top = 30
    y_mid = top + pu_h + 14
    H = y_mid + 14 + pd_h + 30
    o, x = [], 6
    for i, st in enumerate(cell.stages):
        if st["kind"] == "gate":
            (uw, uh), (dw, dh) = _size(st["pu"]), _size(st["pd"])
            w = max(uw, dw)
            tx = x + w / 2.0 + TERM
            o.append(f'<line class="w rail" data-net="VDD" x1="{tx - 10:g}" y1="{top - 8:g}" x2="{tx + 10:g}" y2="{top - 8:g}"/>')
            _wire(o, tx, top - 8, tx, top + (pu_h - uh), VDD)
            _draw(st["pu"], x + (w - uw) / 2.0, top + (pu_h - uh), uw, uh, o, auto)
            _wire(o, tx, top + pu_h, tx, y_mid + 14, st["out"])
            _draw(st["pd"], x + (w - dw) / 2.0, y_mid + 14, dw, dh, o, auto)
            gy = y_mid + 14 + dh
            _wire(o, tx, gy, tx, y_mid + 14 + pd_h + 6, GND)
            gy = y_mid + 14 + pd_h + 6
            o.append(f'<path class="w gnd" data-net="GND" d="M{tx - 8:g} {gy:g}H{tx + 8:g}L{tx:g} {gy + 8:g}Z"/>')
            _wire(o, tx, y_mid, tx + 20, y_mid, st["out"])
            o.append(f'<circle class="dot" data-net="{_esc(st["out"])}" cx="{tx:g}" cy="{y_mid:g}" r="2.4"/>')
            cls = "on out" if st["out"] in cell.outputs else "on"
            o.append(f'<text class="{cls}" data-net="{_esc(st["out"])}" x="{tx + 23:g}" y="{y_mid + 4:g}">{_esc(st["out"])}</text>')
            label_w = 8 + 7 * len(st["out"])
            if len(cell.stages) > 1:
                o.append(f'<text class="sn" x="{tx:g}" y="12" text-anchor="middle">{i + 1}</text>')
            x += max(w, tx + 23 + label_w - x) + 10
        else:
            w, h = _size(st["tree"])
            tx = x + w / 2.0 + TERM
            y0 = y_mid - h / 2.0
            _draw(st["tree"], x, y0, w, h, o, auto)
            _wire(o, tx, y0 - 8, tx, y0, st["a"])
            _wire(o, tx, y0 + h, tx, y0 + h + 8, st["b"])
            o.append(f'<text class="on" data-net="{_esc(st["a"])}" x="{tx:g}" y="{y0 - 12:g}" text-anchor="middle">{_esc(st["a"])}</text>')
            o.append(f'<text class="on" data-net="{_esc(st["b"])}" x="{tx:g}" y="{y0 + h + 20:g}" text-anchor="middle">{_esc(st["b"])}</text>')
            o.append(f'<text class="sn" x="{tx:g}" y="12" text-anchor="middle">{i + 1}</text>')
            x += w + 14
    W = x + 2
    head = (f'<svg class="schem" viewBox="0 0 {W:g} {H:g}" width="{W:g}" height="{H:g}" role="img" '
            f'aria-label="Transistor schematic of {_esc(cell.name)}: {len(cell.trans)} transistors in {len(cell.stages)} stage(s)">')
    return head + "".join(o) + "</svg>"


# ------------------------------------------------------------------ logic symbols
SYMBOLS = {
    "INV": ("NOT", ["A"]), "BUF": ("BUF", ["A"]),
    "NAND2": ("NAND", ["A1", "A2"]), "NAND3": ("NAND", ["A1", "A2", "A3"]), "NAND4": ("NAND", ["A1", "A2", "A3", "A4"]),
    "NOR2": ("NOR", ["A1", "A2"]), "NOR3": ("NOR", ["A1", "A2", "A3"]), "NOR4": ("NOR", ["A1", "A2", "A3", "A4"]),
    "AND2": ("AND", ["A1", "A2"]), "OR2": ("OR", ["A1", "A2"]),
    "XNOR2": ("XNOR", ["A", "B"]), "XOR2": ("XOR", ["A", "B"]),
    "AOI21": ("NOR", [("AND", ["B1", "B2"]), "A"]),
    "AOI22": ("NOR", [("AND", ["A1", "A2"]), ("AND", ["B1", "B2"])]),
    "AOI211": ("NOR", [("AND", ["C1", "C2"]), "A", "B"]),
    "AOI221": ("NOR", [("AND", ["B1", "B2"]), ("AND", ["C1", "C2"]), "A"]),
    "OAI21": ("NAND", [("OR", ["B1", "B2"]), "A"]),
    "OAI22": ("NAND", [("OR", ["A1", "A2"]), ("OR", ["B1", "B2"])]),
    "OAI211": ("NAND", [("OR", ["C1", "C2"]), "A", "B"]),
    "OAI221": ("NAND", [("OR", ["B1", "B2"]), ("OR", ["C1", "C2"]), "A"]),
    "MUX2": ("MUX", ["A", "B", "S"]),
    "HA": ("BOX", "HA", ["A", "B"], ["S", "CO"]),
    "FA": ("BOX", "FA", ["A", "B", "CI"], ["S", "CO"]),
    "DFF": ("FLOP", ["D", "CK"], ["Q", "QN"], None),
    "DFFR": ("FLOP", ["D", "CK"], ["Q", "QN"], "RN"),
    "DFFS": ("FLOP", ["D", "CK"], ["Q", "QN"], "SN"),
    "CLKBUF": ("BUF", ["A"]),
    "AND3": ("AND", ["A1", "A2", "A3"]), "AND4": ("AND", ["A1", "A2", "A3", "A4"]),
    "OR3": ("OR", ["A1", "A2", "A3"]), "OR4": ("OR", ["A1", "A2", "A3", "A4"]),
    "OAI222": ("NAND", [("OR", ["A1", "A2"]), ("OR", ["B1", "B2"]), ("OR", ["C1", "C2"])]),
}
GW, ROW = 36, 18


def _leaves(node):
    return 1 if isinstance(node, str) else sum(_leaves(k) for k in node[1])


def _depth(node):
    return 0 if isinstance(node, str) else 1 + max(_depth(k) for k in node[1])


def _gate_body(kind, x, y, h):
    """Path for a gate body whose left edge is at x, vertically centred on y, height h. Returns
    (svg, x of the output)."""
    w, t, b = GW, y - h / 2.0, y + h / 2.0
    base = kind.replace("N", "", 1) if kind in ("NAND", "NOR", "XNOR") else kind
    inv = kind in ("NAND", "NOR", "XNOR", "NOT")
    if base in ("NOT", "BUF"):
        d, out = f"M{x:g} {t:g}L{x + w - 8:g} {y:g}L{x:g} {b:g}Z", x + w - 8
    elif base == "AND":
        r = h / 2.0
        d, out = f"M{x:g} {t:g}H{x + w - r:g}A{r:g} {r:g} 0 0 1 {x + w - r:g} {b:g}H{x:g}Z", x + w
    else:  # OR, XOR
        d = (f"M{x:g} {t:g}Q{x + w * 0.6:g} {t:g} {x + w:g} {y:g}Q{x + w * 0.6:g} {b:g} {x:g} {b:g}"
             f"Q{x + 9:g} {y:g} {x:g} {t:g}Z")
        out = x + w
    s = f'<path class="gb" d="{d}"/>'
    if base == "XOR":
        s += f'<path class="ga" d="M{x - 5:g} {t:g}Q{x + 4:g} {y:g} {x - 5:g} {b:g}"/>'
    if inv:
        s += f'<circle class="gb" cx="{out + 4:g}" cy="{y:g}" r="3.5"/>'
        out += 7.5
    return s, out


def _sym(node, x_right, y_top, o):
    """Draw node so that its output is at x_right; it occupies rows from y_top. Returns output y."""
    n = _leaves(node)
    yc = y_top + n * ROW / 2.0
    if isinstance(node, str):
        o.append(f'<text class="pin" data-net="{_esc(node)}" x="14" y="{yc + 3.5:g}" text-anchor="end">{_esc(node)}</text>')
        o.append(f'<line class="w" data-net="{_esc(node)}" x1="18" y1="{yc:g}" x2="{x_right:g}" y2="{yc:g}"/>')
        return yc
    kind, kids = node
    h = max(26, 13 * len(kids) + 4)
    extra = 7.5 if kind in ("NAND", "NOR", "XNOR", "NOT") else 0
    gx = x_right - GW - extra + (8 if kind in ("NOT", "BUF") else 0)
    yy = y_top
    pins = [yc + (i - (len(kids) - 1) / 2.0) * min(13, (h - 8) / max(len(kids) - 1, 1)) for i in range(len(kids))]
    for k, py in zip(kids, pins):
        m = _leaves(k)
        ky = _sym(k, gx - 14, yy, o)
        net = k if isinstance(k, str) else None
        attr = f' data-net="{_esc(net)}"' if net else ""
        o.append(f'<path class="w nofill"{attr} d="M{gx - 14:g} {ky:g}H{gx - 8:g}V{py:g}H{gx + 5:g}"/>')
        yy += m * ROW
    body, _ = _gate_body(kind, gx, yc, h)
    o.append(body)
    return yc


def symbol_svg(cell):
    spec = SYMBOLS[cell.name]
    o = []
    if spec[0] in ("BOX", "FLOP", "MUX"):
        if spec[0] == "MUX":
            ins, outs, H = ["A", "B"], ["Z"], 96
            o.append('<path class="gb" d="M40 12L84 26V66L40 80Z"/>')
            o.append('<text class="pin" x="46" y="33.5">0</text><text class="pin" x="46" y="65.5">1</text>')
            o.append('<line class="w" data-net="S" x1="62" y1="73" x2="62" y2="88"/><text class="pin" data-net="S" x="62" y="99" text-anchor="middle">S</text>')
            ys, yo, x0, x1, H = [30, 62], [46], 40, 84, 104
        else:
            if spec[0] == "BOX":
                title, ins, outs = spec[1], spec[2], spec[3]
            else:
                title, ins, outs = "", spec[1], spec[2]
            rows = max(len(ins), len(outs))
            H = 24 + rows * 22 + (22 if spec[0] == "FLOP" and spec[3] else 0)
            x0, x1 = 40, 96
            o.append(f'<rect class="gb" x="{x0}" y="10" width="{x1 - x0}" height="{rows * 22 + 6}" rx="2"/>')
            if title:
                o.append(f'<text class="bt" x="{(x0 + x1) / 2}" y="{10 + (rows * 22 + 6) / 2 + 4:g}" text-anchor="middle">{title}</text>')
            ys = [24 + i * 22 for i in range(len(ins))]
            yo = [24 + i * 22 for i in range(len(outs))]
            if spec[0] == "FLOP":
                cy = ys[1]
                o.append(f'<path class="ga" d="M{x0} {cy - 6}L{x0 + 9} {cy}L{x0} {cy + 6}"/>')
                if spec[3]:
                    by = 10 + rows * 22 + 6
                    o.append(f'<circle class="gb" cx="{(x0 + x1) / 2}" cy="{by + 3.5}" r="3.5"/>'
                             f'<line class="w" data-net="{spec[3]}" x1="{(x0 + x1) / 2}" y1="{by + 7}" x2="{(x0 + x1) / 2}" y2="{by + 16}"/>'
                             f'<text class="pin" data-net="{spec[3]}" x="{(x0 + x1) / 2}" y="{by + 27}" text-anchor="middle">{spec[3]}</text>')
                    H = by + 32
        for name, y in zip(ins, ys):
            o.append(f'<text class="pin" data-net="{name}" x="14" y="{y + 3.5}" text-anchor="end">{name}</text>'
                     f'<line class="w" data-net="{name}" x1="18" y1="{y}" x2="{x0}" y2="{y}"/>')
            if spec[0] == "FLOP":
                o.append(f'<text class="pin in" x="{x0 + 14 if name == "CK" else x0 + 5}" y="{y + 3.5}">{name}</text>')
        for name, y in zip(outs, yo):
            o.append(f'<line class="w" data-net="{name}" x1="{x1}" y1="{y}" x2="{x1 + 18}" y2="{y}"/>'
                     f'<text class="pin out" data-net="{name}" x="{x1 + 22}" y="{y + 3.5}">{name}</text>')
            if spec[0] == "FLOP":
                o.append(f'<text class="pin in" x="{x1 - 5}" y="{y + 3.5}" text-anchor="end">{name}</text>')
        W = x1 + 50
    else:
        depth = _depth(spec)
        x_out = 22 + depth * (GW + 22) + 8
        H = _leaves(spec) * ROW + 12
        yc = _sym(spec, x_out, 6, o)
        out = cell.outputs[0]
        o.append(f'<line class="w" data-net="{out}" x1="{x_out:g}" y1="{yc:g}" x2="{x_out + 14:g}" y2="{yc:g}"/>')
        o.append(f'<text class="pin out" data-net="{out}" x="{x_out + 18:g}" y="{yc + 3.5:g}">{out}</text>')
        W = x_out + 46
    return (f'<svg class="sym" viewBox="0 0 {W:g} {H:g}" width="{W:g}" height="{H:g}" role="img" '
            f'aria-label="Logic symbol of {_esc(cell.name)}">' + "".join(o) + "</svg>")
