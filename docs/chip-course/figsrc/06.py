"""Lecture 06 figures: the datapath (processing_element.sv)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *


def namedmux(names, w=2.6, **kw):
    """A MUX whose inputs carry names instead of numbers. Anchors .i0 (top) .. .iN, .s (select, bottom), .y."""
    n = len(names)
    pins = [elm.IcPin(name=names[i], side="L", anchorname="i%d" % i) for i in range(n - 1, -1, -1)]
    pins.append(elm.IcPin(side="B", anchorname="s"))
    pins.append(elm.IcPin(side="R", anchorname="y"))
    return elm.Multiplexer(pins=pins, pinspacing=0.9, edgepadH=0.5, size=(w, 0.9 * n + 0.6), **kw).theta(0)


def muxtop(**kw):
    """2:1 MUX with its select pin on top. Anchors .i0 (top input) .i1 .s .y."""
    pins = [elm.IcPin(name="1", side="L", anchorname="i1"), elm.IcPin(name="0", side="L", anchorname="i0"),
            elm.IcPin(side="T", anchorname="s"), elm.IcPin(side="R", anchorname="y")]
    return elm.Multiplexer(pins=pins, pinspacing=0.9, edgepadH=0.5, **kw).theta(0)


def rtl(d, at, lines, **kw):
    """code(), with $ escaped so matplotlib doesn't read $signed(...) as maths."""
    return code(d, at, [l.replace("$", r"\$") for l in lines], **kw)


def legend(d, at, lines, dy=0.5, fontsize=10):
    for i, t in enumerate(lines):
        d.add(elm.Label().at((at[0], at[1] - dy * i)).label(t, fontsize=fontsize, halign="left", color=TAGCOLORS[i]))


# ---- 1. the shape of the file: two registers and one block that computes their next values ----------
with fig("06", "pe-shape") as d:
    nx = d.add(block("always_comb", left=["pe_inst", "pe_inst_valid", "vector_input", "matrix_input", "acc", "out"],
                     right=["acc_next", "out_next"], w=6.6, h=6.2).at((0, 0)))
    wire(d, (nx.pe_inst[0] - 1.6, nx.pe_inst[1]), nx.pe_inst, n=9)
    wire(d, (nx.pe_inst_valid[0] - 1.6, nx.pe_inst_valid[1]), nx.pe_inst_valid)
    wire(d, (nx.vector_input[0] - 1.6, nx.vector_input[1]), nx.vector_input, n=32)
    wire(d, (nx.matrix_input[0] - 1.6, nx.matrix_input[1]), nx.matrix_input, n=32)
    ra = d.add(reg(64, "acc: REG 64").anchor("D").at((nx.acc_next[0] + 2.6, nx.acc_next[1] + 1.6)))
    ro = d.add(reg(32, "out: REG 32").anchor("D").at((nx.out_next[0] + 2.6, nx.out_next[1] - 1.6)))
    xa = nx.acc_next[0] + 1.0
    wire(d, nx.acc_next, (xa, nx.acc_next[1]), (xa, ra.D[1]), ra.D, n=64, label_seg=2)
    xo = nx.out_next[0] + 1.6
    wire(d, nx.out_next, (xo, nx.out_next[1]), (xo, ro.D[1]), ro.D, n=32, label_seg=2)
    tag(d, ra.clk, "clk", color=GREEN); tag(d, ro.clk, "clk", color=GREEN)
    # out -> vector_output, and back
    oend = (ro.Q[0] + 2.6, ro.Q[1])
    wire(d, ro.Q, oend, n=32)
    note(d, (oend[0] + 0.1, oend[1]), "vector_output", color="black", fontsize=12, halign="left")
    ybot = nx.out[1] - 2.0
    tapo = (ro.Q[0] + 0.6, ro.Q[1]); xl2 = nx.out[0] - 0.8
    d.add(elm.Dot().at(tapo))
    wire(d, tapo, (tapo[0], ybot), (xl2, ybot), (xl2, nx.out[1]), nx.out, n=32, label_seg=1, label_at=0.35)
    # acc back
    tapa = (ra.Q[0] + 1.4, ra.Q[1]); ybot2 = ybot - 0.6; xl1 = nx.acc[0] - 1.4
    d.add(elm.Line().at(ra.Q).to(tapa))
    wire(d, tapa, (tapa[0], ybot2), (xl1, ybot2), (xl1, nx.acc[1]), nx.acc, n=64, label_seg=1, label_at=0.6, side="below")
    ntag(d, (ra.D[0] + 3.3, ra.D[1] + 1.1), 1)
    ntag(d, (ro.D[0] + 3.3, ro.D[1] + 1.1), 1)
    ntag(d, (nx.pe_inst[0] + 3.3, nx.pe_inst[1] - 0.2), 2)
    ntag(d, (tapa[0] + 0.4, ybot2 + 1.0), 3)
    ntag(d, (oend[0] - 0.6, oend[1] + 0.45), 4)
    cx = nx.pe_inst[0] - 1.2
    cy = ybot2 - 1.2
    code(d, (cx, cy), [
        "logic [63:0] acc, acc_next;",
        "logic [31:0] out, out_next;",
        "",
        "assign vector_output = out;",
        "",
        "always_comb begin",
        "  // works out acc_next and out_next (the rest of this lecture)",
        "end",
        "",
        "always_ff @(posedge clk, negedge rst_n) begin",
        "  if (!rst_n) begin",
        "    acc <= '0;",
        "    out <= '0;",
        "  end else begin",
        "    acc <= acc_next;",
        "    out <= out_next;",
        "  end",
        "end",
    ], tags={3: 4, 5: 2, 9: 1, 14: 3})
    for i, (t, c) in enumerate([("1: the only registers: acc (64 flip-flops), out (32)", 0),
                                ("2: one always_comb makes both D inputs", 1),
                                ("3: Q loops back: the next value is worked", 2),
                                ("    out from the present one", 2),
                                ("4: the output port is the out register's Q", 3)]):
        d.add(elm.Label().at((cx + 8.6, cy - 0.3 - 0.5 * i)).label(t, fontsize=10, halign="left", color=TAGCOLORS[c]))


# ---- 2. how the buses are cut into lanes ----------------------------------------------------------
with fig("06", "lanes") as d:
    W = 8.0
    def rows(x0, y0, W, total, title):
        note(d, (x0, y0 + 1.25), title, color="black", fontsize=12, halign="left")
        for r, (mode, n) in enumerate([("INT8", 4), ("INT16", 2), ("INT32", 1)]):
            w = total // n
            y = y0 - 1.75 * r
            F = [("k = %d" % k, W / n, "[%d:%d]" % (w * k + w - 1, w * k), None, BLUE if mode == "INT16" else None)
                 for k in range(n - 1, -1, -1)]
            fieldbar(d, (x0, y), F)
            note(d, (x0 - 0.25, y), mode, color=BLUE if mode == "INT16" else "black", fontsize=11, halign="right")
            note(d, (x0 + W + 0.25, y), "%d × %d bits" % (n, w), fontsize=10, halign="left")
    rows(0, 0, W, 32, "vector_input, matrix_input and out: 32 bits each")
    rows(0, -6.8, 2 * W, 64, "acc: 64 bits (each lane twice as wide)")
    note(d, (0, -11.9), "The lane with index k of a w-bit cut is bits [w*k +: w]. k counts from the right.", color="black", halign="left")
    note(d, (0, -12.45), "Blue: the cut used by the recorded run (INT16).", color=BLUE, halign="left")


# ---- 3. one INT16 lane: multiplier, adder, the op MUX, the lane's 32 flip-flops -------------------
with fig("06", "map-mac-lane") as d:
    mu = d.add(block("MUL", left=["A", "B"], right=["Y"], w=2.4, h=2.2).at((0, 0)))
    bus(d, (mu.A[0] - 1.4, mu.A[1]), mu.A, 16)
    note(d, (mu.A[0] - 0.15, mu.A[1] + 0.75), "vector_input[16*k +: 16]", color="black", fontsize=10, halign="right")
    bus(d, (mu.B[0] - 1.4, mu.B[1]), mu.B, 16)
    note(d, (mu.B[0] - 0.15, mu.B[1] - 0.5), "matrix_input[16*k +: 16]", color="black", fontsize=10, halign="right")
    ad = d.add(block("ADD", left=["A", "B"], right=["Y"], w=2.4, h=2.2).anchor("B").at((mu.Y[0] + 1.5, mu.Y[1])))
    bus(d, mu.Y, ad.B, 32)
    m = d.add(namedmux(["MAC", "CLR", "PASS", "RND", "keep"], w=2.4).anchor("i0").at((ad.Y[0] + 1.5, ad.Y[1])))
    bus(d, ad.Y, m.i0, 32)
    stub(d, m.i1, "left", 0.9, n=32)
    note(d, (m.i1[0] - 1.0, m.i1[1]), "0", color="black", fontsize=12, halign="right")
    stub(d, m.i2, "left", 0.9, n=32, color=GREY)
    note(d, (m.i2[0] - 1.0, m.i2[1] - 0.02), "section 9", fontsize=9, halign="right")
    stub(d, m.i3, "left", 0.9, n=32, color=GREY)
    note(d, (m.i3[0] - 1.0, m.i3[1] - 0.02), "section 10", fontsize=9, halign="right")
    # the select is everything the if and the cases look at: pe_inst (9 bits) and pe_inst_valid (1 bit)
    d.add(elm.Line().at(m.s).down(0.9))
    slash(d, (m.s[0], m.s[1] - 0.35), "9 + 1", vertical=True, side="left")
    note(d, (m.s[0] + 0.15, m.s[1] - 0.8), "pe_inst, pe_inst_valid", color="black", fontsize=10, halign="left")
    r = d.add(reg(32, "REG 32").anchor("D").at((m.y[0] + 1.7, m.y[1])))
    bus(d, m.y, r.D, 32)
    tag(d, r.clk, "clk", color=GREEN)
    qend = (r.Q[0] + 1.6, r.Q[1])
    d.add(elm.Line().at(r.Q).to((r.Q[0] + 0.45, r.Q[1])))
    bus(d, (r.Q[0] + 0.45, r.Q[1]), qend, 32)
    note(d, (r.Q[0] + 0.65, r.Q[1] - 0.5), "acc[32*k +: 32]", color="black", fontsize=10, halign="left")
    # feedback: acc lane back to the adder (over the top) and to the MUX's keep input (underneath)
    tap = (r.Q[0] + 0.45, r.Q[1]); top = ad.A[1] + 2.0; xl = ad.A[0] - 0.7
    d.add(elm.Dot().at(tap))
    path(d, tap, (tap[0], top), (xl, top), (xl, ad.A[1]), ad.A, n=32, label_seg=1)
    xk = m.i4[0] - 2.2; ylow = m.s[1] - 1.5
    tap2 = tap
    path(d, tap2, (tap2[0], ylow), (xk, ylow), (xk, m.i4[1]), m.i4, n=32, label_seg=1)
    ntag(d, (mu.A[0] + 1.2, mu.A[1] + 1.25), 1)
    ntag(d, (ad.A[0] + 1.2, ad.A[1] + 1.25), 2)
    ntag(d, (mu.A[0] - 1.75, mu.A[1] - 0.45), 3)
    ntag(d, (m.i0[0] + 1.5, m.i0[1] + 1.0), 4)
    ntag(d, (r.D[0] + 0.3, r.D[1] + 1.25), 5)
    cx = mu.A[0] - 3.6
    cy = ylow - 1.3
    rtl(d, (cx, cy), [
        "acc_next[32*k +: 32] = $signed(acc[32*k +: 32])",
        "    + $signed(vector_input[16*k +: 16]) * $signed(matrix_input[16*k +: 16]);",
        "",
        "acc <= acc_next;      // in the always_ff",
    ], tags={0: 2, 1: 1, 3: 5})
    legend(d, (cx, cy - 2.6), [
        "1: * is the multiplier: 16 × 16 bits in, 32 out",
        "2: + is the adder, 32 bits",
        "3: [16*k +: 16] is the lane's slice of each input",
        "4: the if and case around this line are the MUX; its output is acc_next",
        "5: these 32 flip-flops are half of the acc register"])


# ---- 4. OUT for one INT16 lane: two comparators and two MUXes ------------------------------------
with fig("06", "map-clamp") as d:
    gt = d.add(block("GT", left=["A", "B"], right=["Y"], w=2.4, h=2.0).at((0, 0)))
    lt = d.add(block("LT", left=["A", "B"], right=["Y"], w=2.4, h=2.0).at((0, -3.2)))
    xin = gt.A[0] - 2.4
    bus(d, (xin - 1.4, gt.A[1]), (xin, gt.A[1]), 32)
    note(d, (xin - 1.5, gt.A[1] + 0.7), "acc[32*k +: 32]", color="black", fontsize=10, halign="left")
    d.add(elm.Line().at((xin, gt.A[1])).to(gt.A))
    d.add(elm.Dot().at((xin, gt.A[1])))
    path(d, (xin, gt.A[1]), (xin, lt.A[1]), lt.A, n=32, label_seg=1)
    stub(d, gt.B, "left", 0.9, n=32); note(d, (gt.B[0] - 1.0, gt.B[1]), "32767", color="black", fontsize=10, halign="right")
    stub(d, lt.B, "left", 0.9, n=32); note(d, (lt.B[0] - 1.0, lt.B[1]), "−32768", color="black", fontsize=10, halign="right")
    m2 = d.add(muxtop().anchor("i0").at((lt.Y[0] + 2.6, lt.Y[1] - 3.0)))    # inner: too negative?
    m1 = d.add(muxtop().anchor("i0").at((m2.y[0] + 2.6, m2.y[1])))          # outer: too big?
    stub(d, m2.i1, "left", 0.9, n=16); note(d, (m2.i1[0] - 1.0, m2.i1[1]), "16'h8000", color="black", fontsize=10, halign="right")
    ylo = m2.i0[1]
    d.add(elm.Dot().at((xin, lt.A[1])))
    path(d, (xin, lt.A[1]), (xin, ylo), m2.i0, n=16, label_seg=1, label_at=0.85)
    note(d, (xin + 0.2, ylo + 0.32), "the low 16 bits:  acc[32*k +: 16]", fontsize=10, halign="left")
    path(d, lt.Y, (m2.s[0], lt.Y[1]), m2.s)
    bus(d, m2.y, m1.i0, 16)
    stub(d, m1.i1, "left", 0.9, n=16); note(d, (m1.i1[0] - 1.0, m1.i1[1] - 0.05), "16'h7fff", color="black", fontsize=10, halign="right")
    path(d, gt.Y, (m1.s[0], gt.Y[1]), m1.s)
    bus(d, m1.y, (m1.y[0] + 1.4, m1.y[1]), 16)
    note(d, (m1.y[0] + 0.3, m1.y[1] - 0.6), "out_next[16*k +: 16]", color="black", fontsize=10, halign="left")
    ntag(d, (gt.A[0] + 1.2, gt.A[1] + 1.2), 1)
    ntag(d, (lt.A[0] + 1.2, lt.A[1] + 1.2), 2)
    ntag(d, (m1.y[0] + 0.35, m1.y[1] + 1.3), 1)
    ntag(d, (m2.y[0] + 0.35, m2.y[1] + 1.3), 2)
    ntag(d, (xin + 5.4, ylo + 0.35), 3)
    cx = xin - 1.0
    cy = m2.i1[1] - 2.6
    rtl(d, (cx, cy), [
        "out_next[16*k +: 16] =",
        "    ($signed(acc[32*k +: 32]) >  32'sd32767) ? 16'h7fff :",
        "    ($signed(acc[32*k +: 32]) < -32'sd32768) ? 16'h8000 :",
        "                                               acc[32*k +: 16];",
    ], tags={1: 1, 2: 2, 3: 3})
    legend(d, (cx, cy - 2.6), [
        "1: too big?  GT and the outer MUX: the largest 16-bit value",
        "2: too negative?  LT and the inner MUX: the most negative",
        "3: otherwise the lane's low 16 bits, unchanged"])


# ---- 5. the whole PE: seven multipliers, and which mode uses which --------------------------------
with fig("06", "pe-whole", unit=1.0) as d:
    # (label, box height, box width, colour, element width e): each lane takes e bits of vector_input and e of
    # matrix_input, and reads and writes 2e bits of acc (processing_element.sv, the MAC case)
    lanes = [("INT8, k = 3:  MUL 8×8, ADD 16", 0.8, 5.0, None, 8), ("INT8, k = 2:  MUL 8×8, ADD 16", 0.8, 5.0, None, 8),
             ("INT8, k = 1:  MUL 8×8, ADD 16", 0.8, 5.0, None, 8), ("INT8, k = 0:  MUL 8×8, ADD 16", 0.8, 5.0, None, 8),
             ("INT16, k = 1:  MUL 16×16, ADD 32", 1.3, 6.0, BLUE, 16), ("INT16, k = 0:  MUL 16×16, ADD 32", 1.3, 6.0, BLUE, 16),
             ("INT32, k = 0:  MUL 32×32, ADD 64", 2.4, 7.4, None, 32)]
    xin, xacc, xmux = -3.6, -1.5, 8.9
    xsi, xsa, xso = (xin + xacc) / 2, xacc / 2, 8.1      # where the slashes sit: input stubs, acc stubs, outputs
    y = 0.0
    ys = []
    for text, h, w, col, e in lanes:
        yc = y - h / 2
        b = flow.Box(w=w, h=h).at((0, yc)).anchor("W")
        if col: b = b.color(col)
        d.add(b.label(text, fontsize=10, color=col or "black"))
        d.add(elm.Line(arrow="->").at((xin, yc + 0.18)).to((0, yc + 0.18)))
        d.add(elm.Dot(radius=0.06).at((xin, yc + 0.18)))
        slash(d, (xsi, yc + 0.18), "2 × %d" % e, fontsize=9)
        d.add(elm.Line(arrow="->").at((xacc, yc - 0.18)).to((0, yc - 0.18)))
        d.add(elm.Dot(radius=0.06).at((xacc, yc - 0.18)))
        slash(d, (xsa, yc - 0.18), 2 * e, side="below", fontsize=9)
        d.add(elm.Line(arrow="->").at((w, yc)).to((xmux, yc)))
        slash(d, (xso, yc), 2 * e, fontsize=9)
        ys.append(yc)
        y -= h + 0.35
    yp = y - 0.45
    d.add(flow.Box(w=7.4, h=0.9).at((0, yp)).anchor("W").color(GREY).label("PASS:  vector_input only, sign-extended (wires)", fontsize=10, color=GREY))
    d.add(elm.Line(arrow="->").at((xin, yp)).to((0, yp)))
    slash(d, (xsi, yp), 32, fontsize=9)
    d.add(elm.Line(arrow="->").at((7.4, yp)).to((xmux, yp)))
    slash(d, (xso, yp), "3 × 64", fontsize=9)
    yr = yp - 1.35
    d.add(flow.Box(w=6.0, h=0.9).at((0, yr)).anchor("W").color(GREY).label("RND:  round_lane, 7 copies (4 + 2 + 1)", fontsize=10, color=GREY))
    d.add(elm.Line(arrow="->").at((xacc, yr)).to((0, yr)))
    slash(d, (xsa, yr), 64, fontsize=9)
    d.add(elm.Line(arrow="->").at((6.0, yr)).to((xmux, yr)))
    slash(d, (xso, yr), "3 × 64", fontsize=9)
    # input bus and acc feedback bus (vertical)
    ytop = ys[0] + 1.9
    d.add(elm.Line().at((xin, ytop)).to((xin, yp)))
    slash(d, (xin, ys[0] + 1.35), "2 × 32", vertical=True, fontsize=9)
    note(d, (xin - 0.2, ytop + 0.55), "the inputs:\nvector_input,\nmatrix_input", color="black", fontsize=10, halign="left")
    note(d, (xacc, ys[0] + 0.55), "acc", color="black", fontsize=10)
    d.add(elm.Line().at((xacc, ys[0] - 0.18)).to((xacc, ys[0] + 0.3)))
    ybot = yr - 1.4
    d.add(elm.Line().at((xacc, ys[0] - 0.18)).to((xacc, ybot)))
    # the MUX in front of acc
    mtop, mbot = ys[0] + 0.6, yr - 0.6
    d.add(flow.Box(w=1.9, h=mtop - mbot).at((xmux, (mtop + mbot) / 2)).anchor("W").label("MUX\n\nop and\nmode\nchoose", fontsize=10))
    # right-hand column, top to bottom: acc, clamp, MUX, out
    xc = xmux + 1.9 + 1.7           # left edge of the column
    cw = 2.6; xm = xc + cw / 2
    ya, yc2, ym2, yo = -2.0, -5.3, -7.6, -10.3
    d.add(flow.Box(w=cw, h=2.0).at((xc, ya)).anchor("W").label("acc\nREG 64", fontsize=11))
    d.add(elm.Line(arrow="->").at((xmux + 1.9, ya)).to((xc, ya)))
    slash(d, (xmux + 1.9 + 0.7, ya), 64, side="below", fontsize=9)
    note(d, (xmux + 1.9 + 0.85, ya + 0.32), "acc_next", fontsize=9)
    d.add(flow.Box(w=cw, h=1.4).at((xc, yc2)).anchor("W").label("OUT: clamp\n7 copies", fontsize=10))
    d.add(elm.Line(arrow="->").at((xm, ya - 1.0)).to((xm, yc2 + 0.7)))
    slash(d, (xm, ya - 1.35), 64, vertical=True, fontsize=9)
    d.add(flow.Box(w=cw, h=1.0).at((xc, ym2)).anchor("W").label("MUX", fontsize=10))
    d.add(elm.Line(arrow="->").at((xm, yc2 - 0.7)).to((xm, ym2 + 0.5)))
    slash(d, (xm, yc2 - 1.1), "3 × 32", vertical=True, fontsize=9)
    d.add(flow.Box(w=cw, h=2.0).at((xc, yo)).anchor("W").label("out\nREG 32", fontsize=11))
    d.add(elm.Line(arrow="->").at((xm, ym2 - 0.5)).to((xm, yo + 1.0)))
    slash(d, (xm, ym2 - 0.8), 32, vertical=True, side="left", fontsize=9)
    note(d, (xm + 0.25, (ym2 - 0.5 + yo + 1.0) / 2 - 0.1), "out_next", fontsize=9, halign="left")
    d.add(elm.Line(arrow="->").at((xc + cw, yo)).to((xc + cw + 1.2, yo)))
    slash(d, (xc + cw + 0.5, yo), 32, side="below", fontsize=9)
    note(d, (xc + cw + 0.1, yo + 0.4), "vector_output", color="black", fontsize=10, halign="left")
    # acc feedback: tap below acc, left, down, along the bottom, up the acc bus
    ytap = ya - 1.0 - 0.7; xf = xc - 0.8
    d.add(elm.Dot(radius=0.06).at((xm, ytap)))
    path(d, (xm, ytap), (xf, ytap), (xf, ybot), (xacc, ybot), n=64, label_seg=2)
    note(d, ((xacc + xf) / 2, ybot - 0.5), "acc loops back to every adder and to round_lane (the second vertical line)")
    note(d, (xin, ybot - 1.4), "Blue: the two lanes that do useful work in the recorded run (INT16).", color=BLUE, halign="left")
    note(d, (xin, ybot - 1.9), "The other five multiply the same input wires anyway.", color=BLUE, halign="left")
    note(d, (xin, ybot - 2.5), "Grey: hardware the official programs never select.", color=GREY, halign="left")
    note(d, (xin, ybot - 3.0), "Not drawn: the constant 0 for CLR, and the keep inputs of both MUXes.", color=GREY, halign="left")
    note(d, (xin, ybot - 3.6), "Widths: 2 × 8 is two 8-bit buses in one line, the lane's slice of vector_input and of matrix_input.",
         color="black", halign="left")
    note(d, (xin, ybot - 4.1), "3 × 64 (and 3 × 32) is one 64-bit (32-bit) result for each of the three modes.", color="black", halign="left")


# ---- 6. PE 0 in the recorded run, cycles 7 to 12 (lanes written row 0, row 1) --------------------
_wave = {"config": {"hscale": 2}, "signal": [
    {"name": "cycle", "wave": "======", "data": ["7", "8", "9", "10", "11", "12"]},
    {"name": "clk", "wave": "p....."},
    {"name": "pe_inst", "wave": "34..56", "data": ["CLR", "MAC", "OUT", "NOP"]},
    {"name": "matrix_input", "wave": "x345x.", "data": ["1, 3", "2, 0", "−1, 2"]},
    {"name": "vector_input", "wave": "x345x.", "data": ["2, 2", "−1, −1", "3, 3"]},
    {"name": "acc_next", "wave": "3456..", "data": ["0, 0", "2, 6", "0, 6", "−3, 12"]},
    {"name": "acc", "wave": "3.456.", "data": ["0, 0", "2, 6", "0, 6", "−3, 12"]},
    {"name": "out_next", "wave": "3...4.", "data": ["0, 0", "−3, 12"]},
    {"name": "out", "wave": "3....4", "data": ["0, 0", "−3, 12"]},
]}
import figlib as _fl
_d = schemdraw.Drawing(show=False)
_d += TimingDiagram(_wave)
_d.add(elm.Label().at((-2.3, -7.2)).label("Each pair is row 0, row 1 (k = 1, then k = 0).", fontsize=10, halign="left", color=GREY))
_d.add(elm.Label().at((-2.3, -7.7)).label("Hatched: no operation uses the value in that cycle.", fontsize=10, halign="left", color=GREY))
_fl._save(_d, "06", "pe0-timing")
