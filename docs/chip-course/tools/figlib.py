"""Shared figure helpers for the course. A figure script (course/figsrc/NN.py) does:

    import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
    from figlib import *
    with fig("01", "nand-transistors") as d:   # -> course/fig/01/nand-transistors.svg and .png
        ...schemdraw elements...

Run:  build/course-venv/bin/python course/figsrc/01.py
The .svg goes in the lecture; the .png is for the author to LOOK AT before using the figure.
See course/figsrc/_example.py for every idiom, rendered in course/fig/_example/.
"""
import os, contextlib
import schemdraw
import schemdraw.elements as elm
import schemdraw.logic as logic
from schemdraw import flow
from schemdraw.logic import TimingDiagram

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # course/
schemdraw.use("matplotlib")

# Colour carries meaning, never decoration:
BLUE = "#1f5fbf"    # the new thing this figure is about; a path that is conducting / active
RED = "#c0392b"     # trouble: contention, a violated timing rule, metastability
GREY = "#686868"    # not the point: a transistor that is OFF, context from an earlier lecture
GREEN = "#1e8449"   # the clock


def _save(d, lecture, name):
    outdir = os.path.join(ROOT, "fig", lecture)
    os.makedirs(outdir, exist_ok=True)
    d.save(os.path.join(outdir, name + ".svg"))
    d.save(os.path.join(outdir, name + ".png"), dpi=100)
    print("wrote course/fig/%s/%s.svg (+.png)" % (lecture, name))


@contextlib.contextmanager
def fig(lecture, name, unit=2.0, fontsize=13, lw=1.6, **kw):
    """Open a Drawing; on exit save course/fig/<lecture>/<name>.svg and .png."""
    d = schemdraw.Drawing(show=False, unit=unit, fontsize=fontsize, lw=lw, **kw)
    yield d
    _save(d, lecture, name)


def timing(lecture, name, wavejson, **kw):
    """A timing diagram from WaveJSON (WaveDrom syntax): clocks 'p', bits '0'/'1',
    buses '2'..'9' or '=' with 'data', unknown 'x', repeat '.'."""
    d = schemdraw.Drawing(show=False)
    d += TimingDiagram(wavejson, **kw)
    _save(d, lecture, name)


# ---- transistors (vertical channel, gate on the left; .gate .drain .source anchors) -------------
def nmos(**kw):
    """NMOS: conducts when its gate is 1. Source is the BOTTOM terminal, drain the TOP.
    Name the gate with tag(d, t.gate, "A")."""
    return elm.NFet(**kw).theta(0).reverse()

def pmos(**kw):
    """PMOS (bubble on the gate): conducts when its gate is 0. Source is the TOP terminal, drain the BOTTOM."""
    return elm.PFet(**kw).theta(0).reverse()


# ---- boxes for things already built ------------------------------------------------------------
def _an(n):
    return "".join(c for c in n if c.isalnum() or c == "_") or "p"

def block(label, left=(), right=(), top=(), bot=(), clk=False, w=None, h=None, pinspacing=0.9, **kw):
    """A box for something built in an earlier lecture. Pin lists are names, top-to-bottom /
    left-to-right. Each pin becomes an anchor named after it (letters, digits, _ only; e.g. 'd[7:0]' -> .d70).
    clk=True adds the clock triangle at the bottom of the left side (anchor .clk)."""
    pins = []
    for side, names in (("L", list(left)[::-1]), ("R", list(right)[::-1]), ("T", top), ("B", bot)):
        for n in names:
            shown, _, anchor = n.partition("|")      # "S|Y": show S, keep the anchor name .Y
            pins.append(elm.IcPin(name=shown, side=side, anchorname=_an(anchor or shown)))
    if clk:
        pins.insert(0, elm.IcPin(name=">", side="L", anchorname="clk"))
    size = (w, h) if (w and h) else None
    e = elm.Ic(pins=pins, size=size, pinspacing=pinspacing, edgepadW=0.9, edgepadH=0.45, **kw).theta(0)
    return e.label(label, "top", fontsize=12) if label else e

def dff(label="DFF", en=False, **kw):
    """The D flip-flop symbol (lecture 04). Anchors: .D .Q .clk (and .EN if en=True)."""
    return block(label, left=["D", "EN"] if en else ["D"], right=["Q"], clk=True, **kw)

def reg(n, label=None, en=False, **kw):
    """An n-bit register = n DFFs sharing a clock (lecture 04). Anchors: .D .Q .clk (.EN)."""
    return block(label or ("REG %s" % n), left=["D", "EN"] if en else ["D"], right=["Q"], clk=True, **kw)

def mux(n=2, **kw):
    """n:1 multiplexer (lecture 02). Anchors: .i0 .. .i{n-1} (left, i0 on top), .s (select, bottom), .y (right).
    Name the select with tag(d, m.s, "sel", "down")."""
    pins = [elm.IcPin(name=str(i), side="L", anchorname="i%d" % i) for i in range(n - 1, -1, -1)]
    pins.append(elm.IcPin(side="B", anchorname="s"))
    pins.append(elm.IcPin(side="R", anchorname="y"))
    return elm.Multiplexer(pins=pins, pinspacing=0.9, edgepadH=0.5, **kw).theta(0)


# ---- wires -------------------------------------------------------------------------------------
def hv(d, a, b, k=0.5, **kw):
    """An orthogonal wire a -> b: horizontal, vertical at fraction k of the way, horizontal. Never draw diagonals."""
    return d.add(elm.Wire("c", k=k, **kw).at(a).to(b)) if False else _hv(d, a, b, k, **kw)

def _hv(d, a, b, k, **kw):
    xm = a[0] + (b[0] - a[0]) * k
    d.add(elm.Line(**kw).at(a).to((xm, a[1])))
    d.add(elm.Line(**kw).at((xm, a[1])).to((xm, b[1])))
    return d.add(elm.Line(**kw).at((xm, b[1])).to(b))

def path(d, *pts, **kw):
    """A wire through explicit corner points (each segment should be horizontal or vertical)."""
    for a, b in zip(pts, pts[1:]):
        d.add(elm.Line(**kw).at(a).to(b))

def bus(d, start, end, n, **kw):
    """A wire that is really n wires: a line with a slash and the width. Returns the line."""
    ln = d.add(elm.Line(**kw).at(start).to(end))
    mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
    horizontal = abs(end[0] - start[0]) >= abs(end[1] - start[1])
    if horizontal:
        d.add(elm.Line(lw=1.2, **kw).at((mx - 0.12, my - 0.18)).to((mx + 0.12, my + 0.18)))
        d.add(elm.Label().at((mx, my + 0.22)).label(str(n), fontsize=10))
    else:
        d.add(elm.Line(lw=1.2, **kw).at((mx - 0.18, my - 0.12)).to((mx + 0.18, my + 0.12)))
        d.add(elm.Label().at((mx + 0.3, my)).label(str(n), fontsize=10, halign="left"))
    return ln

def tag(d, at, text, side="left", **kw):
    """A short stub ending in a signal name, for inputs/outputs at the edge of a figure."""
    ln = elm.Line(**kw).at(at)
    L = kw.pop("length", 0.7) if False else 0.7
    ln = ln.left(L) if side == "left" else ln.right(L) if side == "right" else ln.up(L) if side == "up" else ln.down(L)
    return d.add(ln.label(text, {"left": "left", "right": "right", "up": "top", "down": "bottom"}[side]))


# ---- schematic + RTL side by side (the "Write" exercise) -----------------------------------------
# The reader redraws a schematic, copies the RTL beside it, and draws arrows from each part of the
# drawing to the code that makes it. A mapping figure shows the same pairing with numbered tags:
# tag(n) on the schematic element, and the same number at the start of the code line.
TAGCOLORS = ["#1f5fbf", "#c0392b", "#1e8449", "#8e44ad", "#d35400", "#16a085", "#7f8c8d", "#b7950b"]

def ntag(d, at, n, ofst=(0.0, 0.0)):
    """A small numbered circle at `at` (plus ofst) on a schematic. Same n = same colour as in code()."""
    c = TAGCOLORS[(n - 1) % len(TAGCOLORS)]
    p = (at[0] + ofst[0], at[1] + ofst[1])
    d.add(flow.Circle(r=0.22).at(p).anchor("center").color(c).fill("white").linewidth(1.4)
          .label(str(n), fontsize=10, color=c))

def code(d, at, lines, tags=None, fontsize=11, lineheight=0.55, title=None):
    """Draw RTL as text, top-left corner at `at`. `lines` is a list of strings (one per line);
    `tags` maps a 0-based line index to a tag number, drawn as a numbered circle left of that line.
    Returns the bottom-left corner. Keep it to what the reader can handwrite: about 15 lines."""
    x, y = at
    tags = tags or {}
    if title:
        d.add(elm.Label().at((x, y + lineheight)).label(title, fontsize=fontsize - 1, halign="left", color=GREY))
    for i, s in enumerate(lines):
        yy = y - i * lineheight
        if i in tags:
            ntag(d, (x - 0.45, yy), tags[i])
        d.add(elm.Label().theta(0).at((x, yy)).label(s.replace(" ", " ") or " ", fontsize=fontsize,
                                           halign="left", valign="center", ofst=(0, 0), font="DejaVu Sans Mono"))
    return (x, y - len(lines) * lineheight)


# ---- additions for the EE271 chip course ---------------------------------------------------------
def wire(d, *pts, n=None, arrow=True, label_seg=0, **kw):
    """A wire through corner points, with an arrowhead at the end and (if n) a bus slash + width on segment label_seg."""
    segs = list(zip(pts, pts[1:]))
    for i, (a, b) in enumerate(segs):
        last = i == len(segs) - 1
        ln = elm.Line(arrow="->", **kw) if (last and arrow) else elm.Line(**kw)
        d.add(ln.at(a).to(b))
        if n is not None and i == label_seg:
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            if abs(b[0] - a[0]) >= abs(b[1] - a[1]):
                d.add(elm.Line(lw=1.2, **kw).at((mx - 0.12, my - 0.18)).to((mx + 0.12, my + 0.18)))
                d.add(elm.Label().at((mx, my + 0.24)).label(str(n), fontsize=10))
            else:
                d.add(elm.Line(lw=1.2, **kw).at((mx - 0.18, my - 0.12)).to((mx + 0.18, my + 0.12)))
                d.add(elm.Label().at((mx + 0.32, my)).label(str(n), fontsize=10, halign="left"))

def note(d, at, text, color=GREY, fontsize=10, halign="center"):
    d.add(elm.Label().at(at).label(text, fontsize=fontsize, halign=halign, color=color))

def fieldbar(d, at, fields, h=0.9, top=True, fontsize=10):
    """A bus drawn as a bar of named fields. fields: (name, width_drawn, bit_range_text, value_text_or_None, color_or_None).
    Returns a list of (x_left, x_right) per field."""
    x, y = at
    spans = []
    for name, w, bits, val, col in fields:
        b = flow.Box(w=w, h=h).at((x, y)).anchor("W")
        if col: b = b.color(col)
        d.add(b.label(name, fontsize=fontsize, color=col or "black"))
        if bits and top:
            d.add(elm.Label().at((x + w / 2, y + h / 2 + 0.28)).label(bits, fontsize=9, color=GREY))
        if val is not None:
            d.add(elm.Label().at((x + w / 2, y - h / 2 - 0.3)).label(val, fontsize=9, font="DejaVu Sans Mono"))
        spans.append((x, x + w))
        x += w
    return spans

# schemdraw measures text by parsing it as XML, which chokes on a bare '&' (as in RTL's &&). Measure an escaped copy.
from schemdraw.backends import svgtext as _svgtext
_orig_size = _svgtext.text_approx_size
def _safe_size(text, *a, **kw):
    return _orig_size(text.replace("&", "+"), *a, **kw)
_svgtext.text_approx_size = _safe_size
