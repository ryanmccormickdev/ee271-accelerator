"""Lecture 05 figures: the whole chip (top.sv)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *

def lbl(d, at, text, halign="right", fontsize=11, color="black"):
    note(d, at, text, color=color, fontsize=fontsize, halign=halign)

# 1. matrix_data cut into one 32-bit slice per PE
with fig("05", "slices") as d:
    cols = ["#1f5fbf", "#c0392b", "#1e8449", None, "#8e44ad", "#d35400"]
    fields = [("PE 0", 2.3, "[511:480]", "i = 0", cols[0]),
              ("PE 1", 2.3, "[479:448]", "i = 1", cols[1]),
              ("PE 2", 2.3, "[447:416]", "i = 2", cols[2]),
              ("…", 1.6, "", None, None),
              ("PE 14", 2.3, "[63:32]", "i = 14", cols[4]),
              ("PE 15", 2.3, "[31:0]", "i = 15", cols[5])]
    spans = fieldbar(d, (0, 0), fields)
    note(d, (-0.3, 0), "matrix_data", color="black", fontsize=12, halign="right")
    note(d, ((spans[0][0] + spans[-1][1]) / 2, -1.6),
         "start bit = 32 × (15 − i),  width = 32.   The leftmost slice is PE 0.", color=BLUE, fontsize=11)

# 2. generate: one instance line, sixteen boxes
with fig("05", "map-generate") as d:
    def pe(y, name, hi, lo):
        b = d.add(block(name, left=["pe_inst", "vector_input", "matrix_input"], right=["vector_output"], w=5.6, h=3.0).at((0, y)))
        for pin, text, n in ((b.pe_inst, "pe_inst", 9), (b.vector_input, "vector_data", 32),
                             (b.matrix_input, "matrix_data[%d:%d]" % (hi, lo), 32)):
            bus(d, (pin[0] - 1.5, pin[1]), pin, n)
            lbl(d, (pin[0] - 1.6, pin[1]), text)
        bus(d, b.vector_output, (b.vector_output[0] + 1.5, b.vector_output[1]), 32)
        lbl(d, (b.vector_output[0] + 1.6, b.vector_output[1]), "output_data[%d:%d]" % (hi, lo), halign="left")
        return b
    b0 = pe(0, "g_pe[0].u_pe", 511, 480)
    b1 = pe(-4.0, "g_pe[1].u_pe", 479, 448)
    note(d, (2.8, -5.5), "⋮   thirteen more   ⋮", color=GREY, fontsize=12)
    b15 = pe(-9.6, "g_pe[15].u_pe", 31, 0)
    ntag(d, (b0.pe_inst[0] + 5.2, b0.pe_inst[1] + 0.9), 1)
    ntag(d, (b0.matrix_input[0] - 0.25, b0.matrix_input[1] + 0.42), 2)
    ntag(d, (b0.vector_input[0] - 0.25, b0.vector_input[1] + 0.42), 3)
    ntag(d, (b0.vector_output[0] + 0.25, b0.vector_output[1] + 0.42), 4)
    cx = b0.vector_output[0] + 6.6
    code(d, (cx, b0.pe_inst[1] + 0.6), [
        "genvar i;",
        "generate",
        "  for (i = 0; i < `PE_COUNT; i++) begin : g_pe",
        "    processing_element u_pe (",
        "      .clk(clk),",
        "      .rst_n(rst_n),",
        "      .pe_inst(pe_inst),",
        "      .pe_inst_valid(pe_inst_valid),",
        "      .vector_input(vector_data),",
        "      .matrix_input(matrix_data[",
        "          32*(`PE_COUNT-1-i) +: 32]),",
        "      .vector_output(output_data[",
        "          32*(`PE_COUNT-1-i) +: 32])",
        "    );",
        "  end",
        "endgenerate",
    ], tags={2: 1, 8: 3, 9: 2, 11: 4})
    for i, t in enumerate(["1: the for makes 16 copies, named g_pe[0] to g_pe[15]",
                           "2: each copy gets its own 32-bit slice of matrix_data",
                           "3: every copy gets the same vector_data and the same pe_inst",
                           "4: each copy drives its own 32-bit slice of output_data"]):
        d.add(elm.Label().at((cx - 0.6, b0.pe_inst[1] - 9.4 - 0.5 * i)).label(t, fontsize=10, halign="left", color=TAGCOLORS[i]))
