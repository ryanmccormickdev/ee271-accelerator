"""Lecture 00 figures: the job."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *

# one lane: multiply, add, remember
with fig("00", "lane") as d:
    mu = d.add(block("MUL", left=["A", "B"], right=["Y"]).at((0, 0)))
    # widths are those of the course's example: INT16 lanes (16-bit elements, 32-bit product and sum)
    tag(d, mu.A, "m  (one matrix element)", n=16); tag(d, mu.B, "v  (one vector element)", n=16)
    ad = d.add(block("ADD", left=["A", "B"], right=["Y"]).anchor("A").at((mu.Y[0] + 2.2, mu.Y[1])))
    bus(d, mu.Y, ad.A, 32, label_at=0.2)
    note(d, (mu.Y[0] + 1.35, mu.Y[1] + 0.3), "m × v")
    ac = d.add(block("acc", left=["in"], right=["out"], w=2.4, h=1.6).anchor("in").at((ad.Y[0] + 1.6, ad.Y[1])))
    bus(d, ad.Y, getattr(ac, "in"), 32)
    out = getattr(ac, "out")
    tap = (out[0] + 1.1, out[1]); low = ad.B[1] - 1.5; left = ad.B[0] - 0.7
    end = (tap[0] + 0.8, out[1])
    bus(d, out, tap, 32)
    d.add(elm.Line().at(tap).to(end))
    note(d, (end[0] + 0.1, end[1]), "the running sum", color="black", fontsize=12, halign="left")
    d.add(elm.Dot().at(tap))
    path(d, tap, (tap[0], low), (left, low), (left, ad.B[1]), ad.B, n=32, label_seg=1)
    note(d, ((left + tap[0]) / 2, low - 0.55), "the old sum goes back into the adder")
    note(d, (getattr(ac, "in")[0] + 1.2, ad.Y[1] + 1.5), "remembers one number\nbetween steps", color=BLUE)
