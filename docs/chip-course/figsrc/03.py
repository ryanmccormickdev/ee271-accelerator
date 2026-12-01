"""Lecture 03 figures: memories and choosing (the buffer)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *

MEMPINS = ["a", "d", "cen", "gwen", "wen"]

def legend(d, at, lines, dy=0.5, fontsize=10):
    for i, t in enumerate(lines):
        d.add(elm.Label().at((at[0], at[1] - dy * i)).label(t, fontsize=fontsize, halign="left", color=TAGCOLORS[i]))

def lbl(d, at, text, halign="right", fontsize=12, color="black"):
    note(d, at, text, color=color, fontsize=fontsize, halign=halign)

# 1. the memory as a box
with fig("03", "mem-box") as d:
    m = d.add(block("memory", left=MEMPINS, right=["q"], clk=True, w=3.4, h=6.0).at((0, 0)))
    # a generic memory: the widths are the module's parameters (array.sv: [AW-1:0] a, [DW-1:0] d, wen, q)
    for pin, text, n in (("a", "address", "AW"), ("d", "data to write", "DW"), ("cen", "0 = memory is on", None),
                         ("gwen", "0 = write at this edge", None), ("wen", "per bit: 0 = write this bit", "DW")):
        p = getattr(m, pin)
        stub(d, p, "left", 1.0, n=n)
        lbl(d, (p[0] - 1.15, p[1]), text)
    tag(d, m.clk, "clk", color=GREEN)
    stub(d, m.q, "right", 1.0, n="DW")
    lbl(d, (m.q[0] + 1.15, m.q[1]), "the word that was read", halign="left")
    note(d, (m.q[0] + 0.3, m.clk[1] - 1.9),
         "At each rising edge it looks at a.\nDuring the next cycle, q shows the word at that address.", color=BLUE)

# 2. real trace: MEM0's a and q, cycles 7..11
timing("03", "read-timing", {"config": {"hscale": 2}, "signal": [
    {"name": "cycle", "wave": "=====", "data": ["7", "8", "9", "10", "11"]},
    {"name": "clk", "wave": "p...."},
    {"name": "a  (buf_inst.mema_offset)", "wave": "3453.", "data": ["0", "1", "2", "0"]},
    {"name": "q  (matrix_data)", "wave": "3.453", "data": ["word 0", "word 1", "word 2", "word 0"]},
]})

# 3. the MEM0 instance, mapped to its box
with fig("03", "map-matrix-mem") as d:
    m = d.add(block("u_matrix_mem", left=MEMPINS, right=["q"], clk=True, w=3.2, h=6.0).at((0, 0)))
    bus(d, (m.a[0] - 1.6, m.a[1]), m.a, 16)
    lbl(d, (m.a[0] - 1.7, m.a[1]), "buf_inst.mema_offset")
    stub(d, m.d, "left", 1.0, n=512)
    lbl(d, (m.d[0] - 1.15, m.d[1]), "(nothing connected)", color=GREY, fontsize=11)
    for pin, text, n in (("cen", "0", None), ("gwen", "1", None), ("wen", "all 1s", 512)):
        p = getattr(m, pin)
        stub(d, p, "left", 1.0, n=n)
        lbl(d, (p[0] - 1.15, p[1]), text)
    tag(d, m.clk, "clk", color=GREEN)
    bus(d, m.q, (m.q[0] + 1.6, m.q[1]), 512)
    lbl(d, (m.q[0] + 1.7, m.q[1]), "matrix_data", halign="left")
    ntag(d, (m.a[0] + 1.6, m.a[1] + 1.45), 1)
    ntag(d, (m.a[0] - 0.25, m.a[1] + 0.5), 2)
    ntag(d, (m.d[0] - 4.7, m.d[1]), 3)
    ntag(d, (m.gwen[0] - 2.2, m.gwen[1]), 4)
    ntag(d, (m.q[0] + 0.25, m.q[1] + 0.5), 5)
    cx = m.q[0] + 5.2
    code(d, (cx, m.a[1] + 1.2), [
        "array #(",
        "    .DW(`MEM0_BITWIDTH),",
        "    .NW(`MEM0_DEPTH),",
        "    .AW(`MEM0_ADDR_WIDTH)",
        ") u_matrix_mem (",
        "    .clk(clk),",
        "    .cen('0),",
        "    .wen('1),",
        "    .gwen('1),",
        "    .a(buf_inst.mema_offset),",
        "    .d(),",
        "    .q(matrix_data)",
        ");",
    ], tags={0: 1, 6: 4, 9: 2, 10: 3, 11: 5})
    legend(d, (m.a[0] - 4.6, m.clk[1] - 1.5), [
        "1: the parameters set the size: 512 bits wide, 65,536 words, 16 address bits",
        "2: the address is the instruction's address a, straight from the wire",
        "3: empty parentheses: this port is left unconnected",
        "4: on, and never writing: MEM0 only reads",
        "5: the word that comes out is the buffer's output port matrix_data",
    ])

# 4. always_comb + case = a MUX
with fig("03", "map-case") as d:
    m = d.add(mux(4).at((0, 0)))
    for pin, name in ((m.i0, "a"), (m.i1, "b"), (m.i2, "c"), (m.i3, "d")):
        tag(d, pin, name, n=8)
    tag(d, m.s, "sel", "down", n=2)      # four inputs: the select is 2 bits (2'd0 .. 2'd3)
    bus(d, m.y, (m.y[0] + 1.4, m.y[1]), 8)
    lbl(d, (m.y[0] + 1.5, m.y[1]), "y", halign="left")
    ntag(d, (m.y[0] + 0.3, m.y[1] + 0.5), 1)
    ntag(d, (m.i3[0] + 1.0, m.i3[1] + 2.2), 2)
    ntag(d, (m.s[0] + 1.0, m.s[1] - 0.5), 3)
    cx = m.y[0] + 4.2
    code(d, (cx, m.i0[1] + 0.6), [
        "always_comb begin",
        "  case (sel)",
        "    2'd0: y = a;",
        "    2'd1: y = b;",
        "    2'd2: y = c;",
        "    2'd3: y = d;",
        "  endcase",
        "end",
    ], tags={0: 1, 1: 3, 2: 2})
    legend(d, (cx - 0.6, m.i0[1] - 4.6), [
        "1: always_comb and = : y is a wire, not a register",
        "2: each label is one input of the MUX",
        "3: the case expression is the select",
    ])

# 5. the vector path: element number -> word address -> word -> the wanted part
with fig("03", "vector-path") as d:
    ad = d.add(block("u_addr_dec", left=["element number|e", "mode|m"], right=["|y"], w=4.0, h=2.4).at((0, 0)))
    mem = d.add(block(None, left=["a"], right=["q"], clk=True, w=2.4, h=2.4).anchor("a").at((ad.y[0] + 2.4, ad.y[1])))
    dd = d.add(block("u_data_dec", left=["word|w", "element number|e", "mode|m"], right=["|y"], w=4.0, h=3.3)
               .anchor("w").at((mem.q[0] + 2.4, mem.q[1])))
    xin = ad.e[0] - 2.2
    bus(d, (xin, ad.e[1]), ad.e, 16, label_at=0.75)
    lbl(d, (xin - 0.1, ad.e[1]), "buf_inst.memb_offset")
    bus(d, (xin, ad.m[1]), ad.m, 2, label_at=0.75)
    lbl(d, (xin - 0.1, ad.m[1]), "buf_inst.mode")
    wire(d, ad.y, mem.a, n=14)
    note(d, ((ad.y[0] + mem.a[0]) / 2, ad.y[1] - 0.45), "mem1_addr", fontsize=10, color="black")
    wire(d, mem.q, dd.w, n=32)
    note(d, ((mem.q[0] + dd.w[0]) / 2, mem.q[1] - 0.45), "mem1_word", fontsize=10, color="black")
    bus(d, dd.y, (dd.y[0] + 1.3, dd.y[1]), 32)
    lbl(d, (dd.y[0] + 1.4, dd.y[1]), "vector_data", halign="left")
    # the two delay registers, below, on the same vertical line as MEM1
    r1 = d.add(block(None, left=["D"], right=["Q"], clk=True, w=2.4, h=2.4).anchor("D").at((mem.a[0], ad.m[1] - 3.2)))
    r2 = d.add(block(None, left=["D"], right=["Q"], clk=True, w=2.4, h=2.4).anchor("D").at((mem.a[0], r1.D[1] - 3.4)))
    for e, name, top in ((mem, "MEM1", mem.a[1]), (r1, "memb_q  (REG 16)", r1.D[1]), (r2, "mode_q  (REG 2)", r2.D[1])):
        note(d, (mem.a[0] - 0.1, top + 1.05), name, color="black", fontsize=12, halign="right")
    t1 = (xin + 0.9, ad.e[1]); t2 = (xin + 0.4, ad.m[1])
    d.add(elm.Dot().at(t1)); d.add(elm.Dot().at(t2))
    wire(d, t1, (t1[0], r1.D[1]), r1.D, n=16, label_seg=1, label_at=0.3)
    wire(d, t2, (t2[0], r2.D[1]), r2.D, n=2, label_seg=1, label_at=0.3)
    xq1 = dd.e[0] - 1.3; xq2 = dd.m[0] - 0.7
    wire(d, r1.Q, (xq1, r1.Q[1]), (xq1, dd.e[1]), dd.e, n=16, label_seg=0)
    wire(d, r2.Q, (xq2, r2.Q[1]), (xq2, dd.m[1]), dd.m, n=2, label_seg=0)
    tag(d, mem.clk, "clk", color=GREEN); tag(d, r1.clk, "clk", color=GREEN); tag(d, r2.clk, "clk", color=GREEN)
    # the cycle boundary runs through the three clocked boxes
    xb = mem.a[0] + 1.2
    ytop = ad.e[1] + 2.0; ybot = r2.clk[1] - 1.2
    d.add(elm.Line(ls="--", color=BLUE, lw=1.2).at((xb, ytop)).to((xb, ybot)))
    note(d, (xb - 0.3, ytop + 0.1), "the READ's cycle", color=BLUE, fontsize=11, halign="right")
    note(d, (xb + 0.3, ytop + 0.1), "one cycle later", color=BLUE, fontsize=11, halign="left")
    note(d, (xb, ybot - 0.5),
         "Three things cross the line together: the word from MEM1, memb_q and mode_q.", color=BLUE, fontsize=10)

# 6. the write path: MEM2 writes one cycle after the WRITE instruction
with fig("03", "write-path") as d:
    m = d.add(block("u_output_mem", left=MEMPINS, right=["q"], clk=True, w=3.2, h=6.0).at((0, 0)))
    ra = d.add(reg(16, "wr_addr").anchor("Q").at((m.a[0] - 2.4, m.a[1] + 1.6)))
    wire(d, ra.Q, (m.a[0] - 1.0, ra.Q[1]), (m.a[0] - 1.0, m.a[1]), m.a, n=16, label_seg=0)
    bus(d, (ra.D[0] - 1.6, ra.D[1]), ra.D, 16)
    lbl(d, (ra.D[0] - 1.7, ra.D[1]), "buf_inst.mema_offset")
    bus(d, (m.d[0] - 6.4, m.d[1]), m.d, 512)
    lbl(d, (m.d[0] - 6.5, m.d[1]), "output_data")
    stub(d, m.cen, "left", 1.0); lbl(d, (m.cen[0] - 1.15, m.cen[1]), "0")
    stub(d, m.wen, "left", 1.0, n=512); lbl(d, (m.wen[0] - 1.15, m.wen[1]), "all 0s")
    # wr_pending -> NOT -> gwen
    yg = m.clk[1] - 2.4
    f = d.add(dff("wr_pending").anchor("Q").at((m.a[0] - 5.6, yg)))
    inv = d.add(logic.Not().right().anchor("in1").at((f.Q[0] + 0.8, f.Q[1])))
    d.add(elm.Line().at(f.Q).to(inv.in1))
    xg = m.gwen[0] - 2.6
    wire(d, inv.out, (xg + 0.0, inv.out[1]), (xg, m.gwen[1]), m.gwen)
    note(d, (inv.out[0] + 0.2, inv.out[1] - 0.45), "write_control_n", fontsize=10, color="black", halign="left")
    d.add(elm.Line().at(f.D).left(0.9))
    lbl(d, (f.D[0] - 1.05, f.D[1]), "valid WRITE this cycle?\n(lecture 02's EQ and AND)", fontsize=11)
    tag(d, m.clk, "clk", color=GREEN); tag(d, ra.clk, "clk", color=GREEN); tag(d, f.clk, "clk", color=GREEN)
    stub(d, m.q, "right", 1.0, n=512)
    lbl(d, (m.q[0] + 1.15, m.q[1]), "(nothing connected)", halign="left", color=GREY, fontsize=11)
    ntag(d, (ra.D[0] - 0.45, ra.D[1] + 0.95), 1)
    ntag(d, (f.D[0] - 0.45, f.D[1] + 0.95), 2)
    ntag(d, (inv.out[0] - 0.5, inv.out[1] + 0.6), 3)
    ntag(d, (m.d[0] - 4.6, m.d[1] + 0.5), 4)
    legend(d, (m.a[0] - 10.9, f.clk[1] - 1.3), [
        "1: wr_addr is last cycle's address a",
        "2: wr_pending is 1 the cycle after a valid WRITE",
        "3: gwen is active-low, so the write happens when wr_pending is 1",
        "4: by then output_data carries what the PEs' OUT produced",
    ])
