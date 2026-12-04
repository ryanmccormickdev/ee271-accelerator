"""Lecture 04 figures: control (controller.sv and instruction_memory.sv)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *


def legend(d, at, lines, dy=0.5, fontsize=10):
    """Numbered-tag legend: one coloured line per tag, top-left at `at`."""
    for i, t in enumerate(lines):
        d.add(elm.Label().at((at[0], at[1] - dy * i)).label(t, fontsize=fontsize, halign="left", color=TAGCOLORS[i]))


def name(d, at, text, halign="left", fontsize=12):
    note(d, at, text, color="black", fontsize=fontsize, halign=halign)


def sel(d, m, text, n=None, drop=0.7):
    """Name a MUX's select: a stub down from .s with the name centred under it, and an optional numbered tag left of the stub."""
    d.add(elm.Line().at(m.s).down(drop))
    note(d, (m.s[0], m.s[1] - drop - 0.3), text, color="black", fontsize=12)
    if n:
        ntag(d, (m.s[0] - 0.5, m.s[1] - 0.4), n)


def op(d, text, at_Y):
    """A small one-input arithmetic block (like '+ 1') whose output pin sits at at_Y. Anchors .A (input) and .Y."""
    b = d.add(block("", left=["|A"], right=["|Y"], w=1.5, h=1.1).anchor("Y").at(at_Y))
    note(d, ((b.A[0] + b.Y[0]) / 2, b.A[1]), text, color="black", fontsize=12)
    return b


# real trace: the MAC instruction repeating three times (cycles 6..10 of the example run)
timing("04", "rep-timing", {"signal": [
    {"name": "cycle", "wave": "=====", "data": ["6", "7", "8", "9", "10"]},
    {"name": "clk", "wave": "p...."},
    {"name": "cur holds", "wave": "34..5", "data": ["CLR", "MAC", "OUT"]},
    {"name": "cur.count", "wave": "3456.", "data": ["0", "2", "1", "0"]},
    {"name": "cur.buf_instruction.mema_offset", "wave": "3.456", "data": ["0", "1", "2", "0"]},
    {"name": "cur.buf_instruction.memb_offset", "wave": "3.456", "data": ["0", "1", "2", "0"]},
], "config": {"hscale": 1.5}})

# the state diagram
with fig("04", "state-diagram") as d:
    R = 1.25; X = 7.4
    a = d.add(flow.Circle(r=R).at((0, 0)).anchor("center").label("IDLE", fontsize=13))
    b = d.add(flow.Circle(r=R).at((X, 0)).anchor("center").label("EXECUTING", fontsize=12))
    # IDLE -> EXECUTING (upper arc), EXECUTING -> IDLE (lower arc)
    d.add(elm.Arc2(arrow="->", k=0.25, color=BLUE).at((0.9, 0.95)).to((X - 0.9, 0.95)))
    note(d, (X / 2, 2.25), "inst_exec_begins", color=BLUE, fontsize=12)
    d.add(elm.Arc2(arrow="->", k=0.25).at((X - 0.9, -0.95)).to((0.9, -0.95)))
    note(d, (X / 2, -2.25), "last_rep  &&  !inst_valid", color="black", fontsize=12)
    # stay in EXECUTING
    d.add(elm.ArcLoop(arrow="->", radius=0.8).at((X + 1.05, 0.75)).to((X + 1.05, -0.75)))
    note(d, (X + 2.95, 0.4), "!last_rep", color="black", fontsize=12, halign="left")
    note(d, (X + 2.95, -0.4), "inst_exec_begins", color=BLUE, fontsize=12, halign="left")
    # stay in IDLE
    d.add(elm.ArcLoop(arrow="->", radius=0.8).at((-1.05, -0.75)).to((-1.05, 0.75)))
    note(d, (-2.95, 0), "!inst_valid", color="black", fontsize=12, halign="right")
    # reset
    d.add(elm.Line(arrow="->", color=GREY).at((0, 3.0)).to((0, R + 0.05)))
    note(d, (0, 3.3), "rst_n = 0", color=GREY, fontsize=11)
    note(d, (0, -R - 0.75), "buf_inst_valid = 0", fontsize=11)
    note(d, (X, -R - 0.75), "buf_inst_valid = 1", fontsize=11)

# else-if is a chain of MUXes: the generic two-condition case
with fig("04", "map-else-if") as d:
    m2 = d.add(mux(2).at((0, 0)))
    m1 = d.add(mux(2).anchor("i0").at((m2.y[0] + 1.6, m2.y[1])))
    bus(d, m2.y, m1.i0, 8)
    r = d.add(reg(8).anchor("D").at((m1.y[0] + 1.5, m1.y[1])))
    bus(d, m1.y, r.D, 8)
    end = (r.Q[0] + 2.0, r.Q[1])
    bus(d, r.Q, end, 8)
    name(d, (end[0] + 0.1, end[1]), "q")
    tag(d, m1.i1, "x", n=8); tag(d, m2.i1, "y", n=8)
    sel(d, m1, "a", 1); sel(d, m2, "b", 2); tag(d, r.clk, "clk", color=GREEN)
    # keep: q loops back to the last MUX's 0 input
    tap = (r.Q[0] + 0.6, r.Q[1]); top = m2.i0[1] + 2.5; left = m2.i0[0] - 1.0
    d.add(elm.Dot().at(tap))
    path(d, tap, (tap[0], top), (left, top), (left, m2.i0[1]), m2.i0, n=8, label_seg=1)
    ntag(d, (left + 0.6, top + 0.35), 3)
    cx = m2.i0[0] - 0.4; cy = m1.s[1] - 2.2
    code(d, (cx, cy), [
        "always_ff @(posedge clk)",
        "  if (a)      q <= x;",
        "  else if (b) q <= y;",
    ], tags={1: 1, 2: 2})
    legend(d, (cx + 6.0, cy + 0.3), [
        "1: the first condition is the MUX nearest the register:\n    when a is 1, q takes x, whatever b is",
        "2: the second condition only matters when a is 0",
        "3: no final else: when neither is 1, q keeps its value",
    ], dy=0.75)

# the real chain, for one field of cur: cur.count
with fig("04", "map-count") as d:
    SZ = dict(size=(1.5, 3.4))
    m3 = d.add(mux(2, **SZ).at((0, 0)))
    m2 = d.add(mux(2, **SZ).anchor("i0").at((m3.y[0] + 2.5, m3.y[1])))
    m1 = d.add(mux(2, **SZ).anchor("i0").at((m2.y[0] + 2.3, m2.y[1])))
    bus(d, m3.y, m2.i0, 16); bus(d, m2.y, m1.i0, 16)
    r = d.add(block("REG 16", left=["D"], right=["Q"], bot=["R"], clk=True, w=2.6, h=2.8).anchor("D").at((m1.y[0] + 1.1, m1.y[1])))
    bus(d, m1.y, r.D, 16)
    d.add(flow.Circle(r=0.13).at((r.R[0], r.R[1] - 0.13)).anchor("center").fill("white"))
    d.add(elm.Line().at((r.R[0], r.R[1] - 0.26)).down(0.55).label("rst_n", "bottom"))
    end = (r.Q[0] + 1.7, r.Q[1])
    bus(d, r.Q, end, 16)
    name(d, (end[0] + 0.1, end[1]), "cur.count")
    tag(d, r.clk, "clk", color=GREEN)
    # inputs
    tag(d, m1.i1, "inst.count", n=16, length=0.7)
    sel(d, m1, "inst_exec_begins", 2)
    sel(d, m2, "last_rep", 3)
    sel(d, m3, "state == EXECUTING", 4)
    # the minus-one block feeding m3.i1
    sub = op(d, "− 1", (m3.i1[0] - 0.7, m3.i1[1]))
    bus(d, sub.Y, m3.i1, 16)
    # keep loop: cur.count back to sub.A, m3.i0 and m2.i1
    tap = (r.Q[0] + 0.5, r.Q[1]); top = m3.i0[1] + 2.0; left = sub.A[0] - 0.7
    d.add(elm.Dot().at(tap))
    path(d, tap, (tap[0], top), (left, top), (left, sub.A[1]), sub.A, n=16, label_seg=1)
    d.add(elm.Dot().at((left, m3.i0[1])))
    d.add(elm.Line().at((left, m3.i0[1])).to(m3.i0))
    tag(d, m2.i1, "cur.count", n=16, length=0.7)
    note(d, (left + 0.1, top + 0.3), "cur.count, looped back", fontsize=10, halign="left")
    ntag(d, (r.R[0] - 0.65, r.R[1] - 0.5), 1)
    cx = left + 0.2; cy = m3.s[1] - 2.3
    code(d, (cx, cy), [
        "always_ff @(posedge clk, negedge rst_n) begin",
        "    if (!rst_n) begin",
        "        cur   <= '0;",
        "    end else if (inst_exec_begins) begin",
        "        cur   <= inst;",
        "    end else if (last_rep) begin",
        "        // cur is not mentioned: keep",
        "    end else if (state == EXECUTING) begin",
        "        cur.count <= cur.count - 1'b1;",
        "    end",
        "end",
    ], tags={1: 1, 3: 2, 5: 3, 7: 4})
    legend(d, (cx + 9.4, cy - 0.3), [
        "1: reset is the register's reset pin, not a MUX",
        "2: begins wins over everything else:\n    load the new instruction's count",
        "3: on the last repetition (if nothing begins): keep",
        "4: otherwise, while executing: count down by 1.\n    Not executing: keep",
    ], dy=0.95)

# real trace: tile 0 (cycles 5..12)
timing("04", "tile0-timing", {"signal": [
    {"name": "cycle", "wave": "========", "data": ["5", "6", "7", "8", "9", "10", "11", "12"]},
    {"name": "clk", "wave": "p......."},
    {"name": "state", "wave": "34......", "data": ["IDLE", "EXECUTING"]},
    {"name": "cur holds", "wave": "234..567", "data": ["—", "CLR", "MAC", "OUT", "WRITE", "tile 1 CLR"]},
    {"name": "cur.count", "wave": "3.4563..", "data": ["0", "2", "1", "0", "0"]},
    {"name": "last_rep", "wave": "010.1..."},
    {"name": "inst_exec_begins", "wave": "1.0.1..."},
    {"name": "program_counter", "wave": "345..678", "data": ["0", "1", "2", "3", "4", "5"]},
    {"name": "inst shows", "wave": "345..678", "data": ["CLR", "MAC", "OUT", "WRITE", "tile 1 CLR", "tile 1 MAC"]},
], "config": {"hscale": 2}})

# the instruction memory
with fig("04", "imem") as d:
    m = d.add(mux(2).at((0, 0)))
    pc = d.add(block("REG 7", left=["D"], right=["Q"], bot=["R"], clk=True, w=2.6, h=2.8).anchor("D").at((m.y[0] + 2.6, m.y[1])))
    d.add(flow.Circle(r=0.13).at((pc.R[0], pc.R[1] - 0.13)).anchor("center").fill("white"))
    d.add(elm.Line().at((pc.R[0], pc.R[1] - 0.26)).down(0.55).label("rst_n", "bottom"))
    tag(d, pc.clk, "clk", color=GREEN)
    # mux output: to D and (down) to the memory's address
    node = (m.y[0] + 1.0, m.y[1])
    d.add(elm.Line().at(m.y).to(node)); d.add(elm.Dot().at(node))
    bus(d, node, pc.D, 7)
    note(d, (node[0] + 0.2, node[1] - 3.7), "memory_address", color=BLUE, fontsize=11, halign="left")
    # program_counter out and back
    end = (pc.Q[0] + 2.4, pc.Q[1])
    bus(d, pc.Q, end, 7)
    name(d, (end[0] + 0.1, end[1]), "program_counter")
    add1 = op(d, "+ 1", (m.i1[0] - 0.7, m.i1[1]))
    bus(d, add1.Y, m.i1, 7)
    tap = (pc.Q[0] + 0.6, pc.Q[1]); top = m.i0[1] + 2.5; left = add1.A[0] - 0.7
    d.add(elm.Dot().at(tap))
    path(d, tap, (tap[0], top), (left, top), (left, add1.A[1]), add1.A, n=7, label_seg=1)
    d.add(elm.Dot().at((left, m.i0[1])))
    d.add(elm.Line().at((left, m.i0[1])).to(m.i0))
    sel(d, m, "advance")
    # the memory, below
    mem = d.add(block("array:  128 words of 63 bits", left=["a"], right=["q"], clk=True, w=5.2, h=2.6)
                .anchor("a").at((pc.D[0] - 0.2, m.s[1] - 3.6)))
    path(d, node, (node[0], mem.a[1]))
    wire(d, (node[0], mem.a[1]), mem.a, n=7)
    tag(d, mem.clk, "clk", color=GREEN)
    qend = (mem.q[0] + 2.0, mem.q[1])
    bus(d, mem.q, qend, 63)
    name(d, (qend[0] + 0.1, qend[1]), "inst")
    ntag(d, (pc.D[0] + 2.75, pc.D[1] + 1.2), 1)
    ntag(d, (m.i1[0] + 0.95, m.i1[1] + 1.55), 2)
    ntag(d, (node[0] - 0.5, (node[1] + mem.a[1]) / 2), 3)
    ntag(d, (mem.a[0] + 2.6, mem.a[1] - 0.2), 4)
    legend(d, (left - 0.3, mem.a[1] - 2.6), [
        "1: program_counter: the number of the instruction that inst is showing",
        "2: one MUX: program_counter + 1 when advancing, else program_counter",
        "3: the MUX's output goes to the register's D and to the memory's address",
        "4: the memory and the register take it at the same rising edge",
    ])
    note(d, (m.s[0], m.s[1] - 1.75), "advance_pointer &&\n(program_counter < instruction_count)", fontsize=9)
