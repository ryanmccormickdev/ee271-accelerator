"""Lecture 02 figures: registers."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *

# the two boxes
with fig("02", "dff-reg") as d:
    f = d.add(dff().at((0, 0)))
    tag(d, f.D, "D"); tag(d, f.Q, "Q", "right"); tag(d, f.clk, "clk", color=GREEN)
    note(d, (f.D[0] + 1.3, f.clk[1] - 1.3), "DFF: one bit.\nQ takes D at each rising edge of clk", color=BLUE)
    r = d.add(reg(16).at((7.5, 0)))
    d.add(elm.Line().at(r.D).left(0.4))
    bus(d, (r.D[0] - 1.6, r.D[1]), (r.D[0] - 0.4, r.D[1]), 16)
    bus(d, r.Q, (r.Q[0] + 1.2, r.Q[1]), 16)
    note(d, (r.D[0] - 1.8, r.D[1]), "D", color="black", fontsize=13, halign="right")
    note(d, (r.Q[0] + 1.4, r.Q[1]), "Q", color="black", fontsize=13, halign="left")
    tag(d, r.clk, "clk", color=GREEN)
    note(d, (r.D[0] + 1.3, r.clk[1] - 1.3), "REG 16: sixteen DFFs sharing one clk", color=BLUE)

# memb_q: schematic + RTL
with fig("02", "map-memb-q") as d:
    r = d.add(reg(16, "REG 16").at((0, 0)))
    bus(d, (r.D[0] - 2.2, r.D[1]), r.D, 16)
    note(d, (r.D[0] - 2.3, r.D[1]), "buf_inst.memb_offset", color="black", fontsize=12, halign="right")
    bus(d, r.Q, (r.Q[0] + 1.6, r.Q[1]), 16)
    note(d, (r.Q[0] + 1.7, r.Q[1]), "memb_q", color="black", fontsize=12, halign="left")
    tag(d, r.clk, "clk", color=GREEN)
    ntag(d, (r.D[0] + 2.75, r.D[1] + 1.1), 1)
    ntag(d, (r.D[0] - 1.6, r.D[1] + 0.75), 2)
    ntag(d, (r.clk[0] - 0.9, r.clk[1] - 0.45), 3)
    cx = r.Q[0] + 5.2
    code(d, (cx, 1.2), [
        "logic [15:0] memb_q;",
        "",
        "always_ff @(posedge clk)",
        "  memb_q <= buf_inst.memb_offset;",
    ], tags={0: 1, 2: 3, 3: 2})
    for i, t in enumerate(["1: memb_q, assigned with <=, is the register (16 flip-flops)",
                           "2: the right-hand side is the wire into D",
                           "3: the clock triangle is @(posedge clk)"]):
        d.add(elm.Label().at((cx, -1.6 - 0.5 * i)).label(t, fontsize=10, halign="left", color=TAGCOLORS[i]))

# real trace: memb_q is memb_offset one cycle late (cycles 6..11 of the example run)
timing("02", "delay-timing", {"signal": [
    {"name": "cycle", "wave": "======", "data": ["6", "7", "8", "9", "10", "11"]},
    {"name": "clk", "wave": "p....."},
    {"name": "buf_inst.memb_offset", "wave": "3.453.", "data": ["0", "1", "2", "0"]},
    {"name": "memb_q", "wave": "3..453", "data": ["0", "1", "2", "0"]},
]})

# reset + a little logic on D: wr_pending
with fig("02", "map-wr-pending") as d:
    eq = d.add(block("EQ", left=["A", "B"], right=["Y"]).at((0, 0)))
    bus(d, (eq.A[0] - 1.6, eq.A[1]), eq.A, 2)
    note(d, (eq.A[0] - 1.7, eq.A[1]), "buf_inst.opcode", color="black", fontsize=12, halign="right")
    bus(d, (eq.B[0] - 1.6, eq.B[1]), eq.B, 2)
    note(d, (eq.B[0] - 1.7, eq.B[1]), "1  (`BUF_WRITE)", color="black", fontsize=12, halign="right")
    g = d.add(logic.And().right().anchor("in2").at((eq.Y[0] + 1.6, eq.Y[1] + 0.6)))
    path(d, eq.Y, (eq.Y[0] + 0.8, eq.Y[1]), (eq.Y[0] + 0.8, g.in2[1]), g.in2)
    yv = g.in1[1]
    path(d, (eq.A[0] - 1.6, yv + 1.3), (g.in1[0] - 0.6, yv + 1.3), (g.in1[0] - 0.6, yv), g.in1)
    note(d, (eq.A[0] - 1.7, yv + 1.3), "buf_inst_valid", color="black", fontsize=12, halign="right")
    f = d.add(block("DFF", left=["D"], right=["Q"], bot=["R"], clk=True, w=2.6, h=2.6).anchor("D").at((g.out[0] + 2.6, g.out[1])))
    d.add(elm.Line().at(g.out).to(f.D))
    d.add(elm.Line().at(f.Q).right(1.2))
    note(d, (f.Q[0] + 1.3, f.Q[1]), "wr_pending", color="black", fontsize=12, halign="left")
    tag(d, f.clk, "clk", color=GREEN)
    d.add(flow.Circle(r=0.13).at((f.R[0], f.R[1] - 0.13)).anchor("center").fill("white"))
    d.add(elm.Line().at((f.R[0], f.R[1] - 0.26)).down(0.6).label("rst_n", "bottom"))
    ntag(d, (f.D[0] + 2.4, f.D[1] + 0.95), 1)
    ntag(d, (g.out[0] - 0.5, g.out[1] + 0.85), 2)
    ntag(d, (f.R[0] - 0.6, f.R[1] - 0.45), 3)
    cx = eq.A[0] - 1.0
    code(d, (cx, -2.6), [
        "logic wr_pending;",
        "",
        "always_ff @(posedge clk, negedge rst_n)",
        "  if (!rst_n)",
        "    wr_pending <= 1'b0;",
        "  else",
        "    wr_pending <= buf_inst_valid &&",
        "        (buf_inst.opcode == `BUF_WRITE);",
    ], tags={0: 1, 3: 3, 6: 2})
    for i, t in enumerate(["1: wr_pending is one flip-flop",
                           "2: the else branch is the logic on D: an EQ and an AND",
                           "3: the if (!rst_n) branch is the reset pin R (bubble: acts when rst_n = 0)"]):
        d.add(elm.Label().at((cx + 8.2, -2.9 - 0.55 * i)).label(t, fontsize=10, halign="left", color=TAGCOLORS[i]))

# if / else in front of D: a MUX
with fig("02", "map-if-else") as d:
    m = d.add(mux(2).at((0, 0)))
    r = d.add(reg(8).anchor("D").at((m.y[0] + 1.5, m.y[1])))
    d.add(elm.Line().at(m.y).to(r.D))
    bus(d, r.Q, (r.Q[0] + 1.6, r.Q[1]), 8)
    note(d, (r.Q[0] + 1.7, r.Q[1]), "q", color="black", fontsize=12, halign="left")
    tag(d, m.i1, "a"); tag(d, m.i0, "b"); tag(d, m.s, "load", "down"); tag(d, r.clk, "clk", color=GREEN)
    ntag(d, (r.D[0] + 2.7, r.D[1] + 1.1), 1)
    ntag(d, (m.i1[0] + 0.9, m.i1[1] + 1.5), 2)
    cx = r.Q[0] + 4.0
    code(d, (cx, 1.4), [
        "always_ff @(posedge clk)",
        "  if (load) q <= a;",
        "  else      q <= b;",
    ], tags={0: 1, 1: 2})
    for i, t in enumerate(["1: q is one register: one name, one REG, however many branches assign it",
                           "2: if / else is a MUX in front of D; the condition is its select"]):
        d.add(elm.Label().at((cx - 0.6, -1.3 - 0.5 * i)).label(t, fontsize=10, halign="left", color=TAGCOLORS[i]))

# if without else: keep
with fig("02", "map-keep") as d:
    m = d.add(mux(2).at((0, 0)))
    f = d.add(dff().anchor("D").at((m.y[0] + 1.5, m.y[1])))
    d.add(elm.Line().at(m.y).to(f.D))
    end = (f.Q[0] + 1.8, f.Q[1])
    d.add(elm.Line().at(f.Q).to(end))
    note(d, (end[0] + 0.1, end[1]), "q", color="black", fontsize=12, halign="left")
    tap = (f.Q[0] + 1.0, f.Q[1]); top = m.i0[1] + 2.4; left = m.i0[0] - 1.0
    d.add(elm.Dot().at(tap))
    path(d, tap, (tap[0], top), (left, top), (left, m.i0[1]), m.i0)
    tag(d, m.i1, "d"); tag(d, m.s, "en", "down"); tag(d, f.clk, "clk", color=GREEN)
    ntag(d, (f.D[0] + 2.5, f.D[1] + 1.1), 1)
    ntag(d, (m.i1[0] + 0.9, m.i1[1] + 1.5), 2)
    ntag(d, (tap[0] - 2.0, top + 0.35), 3)
    cx = end[0] + 2.6
    code(d, (cx, 1.4), [
        "always_ff @(posedge clk)",
        "  if (en) q <= d;",
    ], tags={0: 1, 1: 2})
    for i, t in enumerate(["1: q is the flip-flop",
                           "2: the if is the MUX in front of D",
                           "3: no else: with en = 0, q keeps its value (the wire looping back)"]):
        d.add(elm.Label().at((cx - 0.6, -0.9 - 0.5 * i)).label(t, fontsize=10, halign="left", color=TAGCOLORS[i]))
