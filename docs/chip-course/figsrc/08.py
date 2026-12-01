"""Lecture 08 figures: the Part 3 design (part2/optimized_verilog/logical)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *


def box(d, x, y, w, h, text, color=None, fontsize=10):
    """A box whose LEFT-MIDDLE is at (x, y). Returns (left, right, top, bottom, mid_y)."""
    b = flow.Box(w=w, h=h).at((x, y)).anchor("W")
    if color: b = b.color(color)
    d.add(b.label(text, fontsize=fontsize, color=color or "black"))
    return x, x + w, y + h / 2, y - h / 2


def arrow(d, a, b, color=None, n=None, label_at=0.5, side=None, **kw):
    """An arrow a -> b. n: bus width, drawn as a slash at fraction label_at of the way (figlib's convention)."""
    ln = elm.Line(arrow="->", **kw).at(a).to(b)
    if color: ln = ln.color(color)
    d.add(ln)
    if n is not None:
        slash_on(d, a, b, n, label_at, side, color)


def line(d, a, b, color=None, n=None, label_at=0.5, side=None, **kw):
    ln = elm.Line(**kw).at(a).to(b)
    if color: ln = ln.color(color)
    d.add(ln)
    if n is not None:
        slash_on(d, a, b, n, label_at, side, color)


# ---- 1. the figure of merit after each step -------------------------------------------------------
with fig("08", "fom-steps", unit=1.0) as d:
    steps = [("Part 2 design, 2.0 ns", 708, None),
             ("1. shorter clock, 1.5 ns", 517, None),
             ("2. pipeline, one rounder, four multipliers, 2.2 ns", 710, RED),
             ("3. decode in the PE, 3 stages, 1.3 ns", 316, None),
             ("4. operand isolation, 1.25 ns", 168, None),
             ("5. valid bit, 1.24 ns (final)", 40.2, BLUE)]
    scale = 10.0 / 710.0
    x0 = 0.0
    for i, (name, v, col) in enumerate(steps):
        y = -1.15 * i
        w = max(v * scale, 0.08)
        b = flow.Box(w=w, h=0.6).at((x0, y)).anchor("W")
        if col: b = b.color(col)
        d.add(b)
        note(d, (x0 - 0.25, y), name, color=col or "black", fontsize=10, halign="right")
        note(d, (x0 + max(w, 100 * scale) + 0.2, y), ("%g" % v), color=col or "black", fontsize=11, halign="left")
    xl = x0 + 100 * scale
    ybot = -1.15 * (len(steps) - 1) - 0.7
    d.add(elm.Line(ls="--", lw=1.2).at((xl, 0.6)).to((xl, ybot)).color(GREEN))
    note(d, (xl + 0.1, ybot - 0.3), "100: full credit at or below this line", color=GREEN, fontsize=10, halign="left")
    line(d, (x0 - 7.6, 0.6), (x0 - 7.6, 0.6), lw=0.01)     # keeps room for the labels on the left


# ---- 2. the final PE as a pipeline -------------------------------------------------------------------
# Bus widths are from part2/optimized_verilog/logical/processing_element.sv: matrix_input, vector_input, m_q, v_q
# 32 each; prod, prod_pipe rows, prod_q, acc, acc_next 64; out 32; opd_inst / pe_inst 9 bits plus a 1-bit valid;
# mul8, mul16, is_pass 3 flip-flops; c_rnd .. c_clr (5), c_mode (2), c_shift (5) = 12 flip-flops.
with fig("08", "pe-pipeline", unit=1.0) as d:
    G, G2 = 1.1, 1.6     # gaps between boxes of the top row: room for an arrow, its slash and the width (G2: "2 × 32")
    # top row: the multiply
    yt = 0.0
    note(d, (-3.3, yt + 0.45), "matrix_input,", color="black", fontsize=10, halign="left")
    note(d, (-3.3, yt + 0.05), "vector_input", color="black", fontsize=10, halign="left")
    note(d, (-3.3, yt - 0.45), "(from the memories)", fontsize=9, halign="left")
    arrow(d, (-1.2, yt), (0, yt), n="2 × 32", label_at=0.5)
    l, r, t, b = box(d, 0, yt, 2.6, 1.6, "zeros unless\ndo_mul", BLUE)
    arrow(d, (r, yt), (r + G2, yt), n="2 × 32", label_at=0.42)
    l1, r1, t1, b1 = box(d, r + G2, yt, 2.3, 2.0, "m_q, v_q\nREG 32 + 32", BLUE, 11)
    arrow(d, (r1, yt), (r1 + G2, yt), n="2 × 32", label_at=0.42)
    l2, r2, t2, b2 = box(d, r1 + G2, yt, 3.5, 2.4, "four multipliers\np0 32×32, p1 16×16\np2 8×8, p3 8×8")
    arrow(d, (r2, yt), (r2 + G, yt), n=64, label_at=0.4)
    note(d, (r2 + 0.45, yt - 0.4), "prod", fontsize=9)
    l3, r3, t3, b3 = box(d, r2 + G, yt, 2.3, 2.0, "prod_pipe\nrow 1\nREG 64", BLUE, 11)
    arrow(d, (r3, yt), (r3 + G, yt), n=64, label_at=0.4)
    l4, r4, t4, b4 = box(d, r3 + G, yt, 2.3, 2.0, "prod_pipe\nrow 2\nREG 64", BLUE, 11)
    arrow(d, (r4, yt), (r4 + G, yt), n=64, label_at=0.4)
    note(d, (r4 + G + 0.1, yt), "prod_q", color="black", fontsize=10, halign="left")
    # the PE's own decode registers under stage 1
    yd = yt - 3.2
    note(d, (-3.3, yd + 0.2), "opd_inst, opd_valid", color="black", fontsize=10, halign="left")
    note(d, (-3.3, yd - 0.25), "(controller, stage 0)", fontsize=9, halign="left")
    xdm = 1.3
    line(d, (-0.2, yd), (xdm, yd), n="9 + 1", label_at=0.45)
    arrow(d, (xdm, yd), (l1, yd))
    ld, rd, td, bd = box(d, l1, yd, 2.3, 1.5, "mul8, mul16,\nis_pass\nREG 3", BLUE)
    xd = (l2 + r2) / 2
    line(d, (rd, yd), (xd, yd), BLUE, n=3)
    arrow(d, (xd, yd), (xd, b2), BLUE)
    note(d, (xd + 0.15, (yd + b2) / 2), "which lanes go to\nwhich multiplier", color=BLUE, fontsize=9, halign="left")
    d.add(elm.Dot(radius=0.06).at((xdm, yd)))
    arrow(d, (xdm, yd), (xdm, b))
    # cycle labels for the top row
    yc = yd - 1.5
    for xa, xb, text in ((l, r1, "cycle t+1: operands arrive;\nregistered at its end"),
                         (l2, r3, "cycle t+2: multiply"),
                         (l4 - 0.2, r4 + 0.2, "cycle t+3: wait\n(retiming uses it)")):
        note(d, ((xa + xb) / 2, yc), text, fontsize=9)
    line(d, (l - 0.2, yc + 0.55), (r4 + 0.4, yc + 0.55), GREY, lw=0.8)

    # bottom row: the commit
    yb = yc - 6.2
    # the PE's own decode registers for the commit stage, above the MUX
    yk = yb + 3.5
    note(d, (-3.3, yk + 0.2), "pe_inst, pe_inst_valid", color="black", fontsize=10, halign="left")
    note(d, (-3.3, yk - 0.25), "(controller, stage LAT−1 = 2)", fontsize=9, halign="left")
    lk, rk, tk, bk = box(d, 2.4, yk, 6.4, 1.5, "c_rnd, c_mac, c_out, c_pass, c_clr,\nc_mode, c_shift:  REG 12", BLUE)
    arrow(d, (0.9, yk), (lk, yk), n="9 + 1", label_at=0.42)
    note(d, (rk + 0.3, yk), "cycle t+3: decoded here,\nregistered at its end", fontsize=9, halign="left")
    note(d, (-3.3, yb + 0.9), "prod_q", color="black", fontsize=10, halign="left")
    arrow(d, (-2.2, yb + 0.9), (0, yb + 0.9), n=64, label_at=0.3)
    la, ra, ta, ba = box(d, 0, yb + 0.9, 2.6, 1.2, "add_lanes\n(one adder)")
    lr, rr, tr, br = box(d, 0, yb - 0.9, 2.6, 1.2, "round_lanes\n(one rounder)", GREY)
    lm, rm, tm, bm = box(d, ra + 1.2, yb, 1.5, 3.4, "MUX")
    arrow(d, (ra, yb + 0.9), (lm, yb + 0.9), n=64, label_at=0.4)
    arrow(d, (rr, yb - 0.9), (lm, yb - 0.9), n=64, label_at=0.4)
    xk = (lm + rm) / 2
    arrow(d, (xk, bk), (xk, tm), BLUE, n=12, label_at=0.3, side="left")
    note(d, (xk + 0.3, (bk + tm) / 2 - 0.1), "what to do this cycle", color=BLUE, fontsize=9, halign="left")
    lac, rac, tac, bac = box(d, rm + 1.6, yb, 2.2, 2.0, "acc\nREG 64", None, 11)
    arrow(d, (rm, yb), (lac, yb), n=64, label_at=0.45, side="below")
    note(d, ((rm + lac) / 2, yb + 0.3), "acc_next", fontsize=9)
    lcl, rcl, tcl, bcl = box(d, rac + 1.5, yb, 2.1, 1.4, "OUT:\nclamp")
    arrow(d, (rac, yb), (lcl, yb), n=64, label_at=0.3)
    lo, ro, to, bo = box(d, rcl + 1.0, yb, 2.2, 2.0, "out\nREG 32", None, 11)
    arrow(d, (rcl, yb), (lo, yb), n=32, label_at=0.4)
    arrow(d, (ro, yb), (ro + 1.0, yb), n=32, label_at=0.4, side="below")
    note(d, (ro + 0.1, yb + 0.35), "vector_output", color="black", fontsize=10, halign="left")
    # acc feedback to the adder and the rounder
    xt = rac + 0.95; yf = bm - 0.9; xf = -0.9
    d.add(elm.Dot(radius=0.06).at((xt, yb)))
    path(d, (xt, yb), (xt, yf), (xf, yf), (xf, yb + 0.6), n=64, label_seg=1)
    arrow(d, (xf, yb + 0.6), (0, yb + 0.6))
    d.add(elm.Dot(radius=0.06).at((xf, yb - 0.9)))
    arrow(d, (xf, yb - 0.9), (0, yb - 0.9))
    note(d, (xf - 0.15, yf + 0.25), "acc", color="black", fontsize=10, halign="right")
    yc2 = yf - 0.9
    note(d, ((lm + ro) / 2, yc2), "cycle t+4: add (or round, clamp, clear); acc and out are written at its end", fontsize=9)
    note(d, (-3.3, yc2 - 1.0), "Blue: what Part 3 added in front of and around the arithmetic.  Grey: built, never run by the tests.",
         fontsize=10, halign="left")
    note(d, (-3.3, yc2 - 1.5), "t is the cycle the instruction's READ is on buf_inst. In Part 2 the accumulator was written at the end of cycle t+1.",
         fontsize=10, halign="left")
    note(d, (-3.3, yc2 - 2.0), "Widths: 2 × 32 is two 32-bit buses in one line (matrix and vector); 9 + 1 is a 9-bit instruction and its one valid wire.",
         fontsize=10, halign="left")


# ---- 3. the slowest path of step 2, and what step 3 did to it --------------------------------------------
with fig("08", "worst-path", unit=1.0) as d:
    def row(y, title, tcol, regs_local):
        note(d, (-0.2, y + 2.3), title, color=tcol, fontsize=11, halign="left")
        l, r, t, b = box(d, 0, y, 2.9, 1.8, "instruction\nregister\n(controller)", None)
        xb = r + 0.9
        d.add(elm.Line(ls="--", lw=1.2).at((xb, y + 1.7)).to((xb, y - 1.7)).color(GREY))
        note(d, (xb, y - 2.0), "module boundary", fontsize=9)
        l1, r1, t1, b1 = box(d, xb + 0.9, y, 2.1, 1.4, "decode:\nmode, PASS")
        # Bus widths, from part2/p3_steps/s4_mult (step 2) and s5_local (step 3): the instruction (mul_inst, later
        # opd_inst) is a pe_inst_t, 9 bits; the decode makes mul8, mul16, is_pass, 3 bits; the 32 x 32 multiplier
        # takes a0 and b0, 32 bits each, and its product is 64 bits.
        x = r1
        if regs_local:
            lq, rq, tq, bq = box(d, x + 0.8, y, 2.3, 1.8, "mul8, mul16,\nis_pass\nREG (in the PE)", BLUE)
            arrow(d, (x, y), (lq, y), n=3, label_at=0.35); x = rq
        l2, r2, t2, b2 = box(d, x + 0.8, y, 2.0, 1.4, "choose\noperands")
        l3, r3, t3, b3 = box(d, r2 + 1.4, y, 2.4, 1.8, "multiplier\n32 × 32")
        l4, r4, t4, b4 = box(d, r3 + 0.9, y, 2.0, 1.8, "product\nregister")
        col = BLUE if regs_local else RED
        arrow(d, (r, y), (l1, y), col if not regs_local else None, lw=2.2 if not regs_local else 1.6, n=9, label_at=0.22)
        if not regs_local:
            arrow(d, (r1, y), (l2, y), RED, lw=2.2, n=3, label_at=0.35)
        else:
            arrow(d, (x, y), (l2, y), BLUE, lw=2.2, n=3, label_at=0.35)
        arrow(d, (r2, y), (l3, y), col, lw=2.2, n="2 × 32", label_at=0.4)
        arrow(d, (r3, y), (l4, y), col, lw=2.2, n=64, label_at=0.35)
        return l1, r4

    a, b = row(0, "Step 2: the path the tool could not make fast", RED, False)
    note(d, (a - 0.2, -2.75), "One clock cycle has to cover all of this. Retiming may move a register through logic,", color=RED, fontsize=10, halign="left")
    note(d, (a - 0.2, -3.2), "but not across the dashed line, so the instruction register stays where it is.", color=RED, fontsize=10, halign="left")
    a2, b2 = row(-7.2, "Step 3: the PE keeps its own registered copy of what the multiplier needs", BLUE, True)
    note(d, (a2 - 0.2, -9.95), "Now the long path starts at a register inside the PE. The boundary is crossed only by a", color=BLUE, fontsize=10, halign="left")
    note(d, (a2 - 0.2, -10.4), "short decode, and extra product registers (not drawn) let retiming split the multiplier.", color=BLUE, fontsize=10, halign="left")
    note(d, (-0.2, -11.4), "Widths: 9 is the PE instruction; 3 is mul8, mul16 and is_pass; 2 × 32 is the two 32-bit operands in one line.",
         fontsize=10, halign="left")


# ---- 4. four multipliers: which lane goes where ------------------------------------------------------------
with fig("08", "four-multipliers", unit=1.0) as d:
    mults = [("p0:  32 × 32", 2.0), ("p1:  16 × 16", 1.3), ("p2:  8 × 8", 0.8), ("p3:  8 × 8", 0.8)]
    cols = [("INT32", ["the one lane", "", "", ""]),
            ("INT16", ["lane 0", "lane 1", "", ""]),
            ("INT8", ["lane 0", "lane 1", "lane 2", "lane 3"])]
    xm = 0.0; wm = 3.2
    xs = [4.2, 7.4, 10.6]; wc = 2.8
    y = 0.0
    note(d, (xm + wm / 2, 1.0), "multiplier", color="black", fontsize=11)
    for (name, _), x in zip(cols, xs):
        note(d, (x + wc / 2, 1.0), name, color="black", fontsize=11)
    for i, (mname, h) in enumerate(mults):
        yc = y - h / 2
        d.add(flow.Box(w=wm, h=h).at((xm, yc)).anchor("W").label(mname, fontsize=11))
        for (cname, uses), x in zip(cols, xs):
            if uses[i]:
                bx = flow.Box(w=wc, h=min(h, 0.8)).at((x, yc)).anchor("W").color(BLUE)
                d.add(bx.label(uses[i], fontsize=10, color=BLUE))
            else:
                note(d, (x + wc / 2, yc), "result not used", fontsize=9)
        y -= h + 0.35
    note(d, (xm, y - 0.4), "A small lane in a big multiplier: both operands are sign-extended to the multiplier's width,",
         fontsize=10, halign="left")
    note(d, (xm, y - 0.9), "and the low bits of its product are the lane's product. Part 2 had 4 + 2 + 1 = 7 multipliers.",
         fontsize=10, halign="left")
