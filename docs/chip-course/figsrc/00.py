"""Lecture 00 figures: the job."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *

# one lane: multiply, add, remember
with fig("00", "lane") as d:
    mu = d.add(block("MUL", left=["A", "B"], right=["Y"]).at((0, 0)))
    tag(d, mu.A, "m  (one matrix element)"); tag(d, mu.B, "v  (one vector element)")
    ad = d.add(block("ADD", left=["A", "B"], right=["Y"]).anchor("A").at((mu.Y[0] + 1.6, mu.Y[1])))
    d.add(elm.Line().at(mu.Y).to(ad.A))
    note(d, ((mu.Y[0] + ad.A[0]) / 2, mu.Y[1] + 0.3), "m × v")
    ac = d.add(block("acc", left=["in"], right=["out"], w=2.4, h=1.6).anchor("in").at((ad.Y[0] + 1.6, ad.Y[1])))
    d.add(elm.Line().at(ad.Y).to(ac.inp if hasattr(ac, "inp") else getattr(ac, "in")))
    out = getattr(ac, "out")
    end = (out[0] + 1.8, out[1])
    d.add(elm.Line().at(out).to(end))
    note(d, (end[0] + 0.1, end[1]), "the running sum", color="black", fontsize=12, halign="left")
    tap = (out[0] + 0.9, out[1]); low = ad.B[1] - 1.5; left = ad.B[0] - 0.7
    d.add(elm.Dot().at(tap))
    path(d, tap, (tap[0], low), (left, low), (left, ad.B[1]), ad.B)
    note(d, ((left + tap[0]) / 2, low - 0.35), "the old sum goes back into the adder")
    note(d, (getattr(ac, "in")[0] + 1.2, ad.Y[1] + 1.5), "remembers one number\nbetween steps", color=BLUE)
