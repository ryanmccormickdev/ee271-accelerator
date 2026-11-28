"""Lecture 01 figures: names for wires."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from figlib import *

# pe_inst_t: 9 wires with three names
with fig("01", "pe-inst-fields") as d:
    fieldbar(d, (0, 0), [("opcode", 2.2, "[8:7]", None, None), ("mode", 2.2, "[6:5]", None, None), ("value", 3.6, "[4:0]", None, None)])
    note(d, (-0.2, 0), "pe_inst", color="black", fontsize=12, halign="right")
    note(d, (4.0, -1.0), "one 9-bit bus; the struct only names its slices", color=BLUE)

# the whole 63-bit instruction, with the bits of instruction 1 of the example
with fig("01", "instruction-fields") as d:
    F = [("opcode", 1.5, "[62:61]", "00", None), ("mode", 1.3, "[60:59]", "01", None),
         ("mema_offset", 2.6, "[58:43]", "0…0", None), ("memb_offset", 2.6, "[42:27]", "0…0", None),
         ("opcode", 1.5, "[26:25]", "00", None), ("mode", 1.3, "[24:23]", "01", None), ("value", 1.4, "[22:18]", "00000", None),
         ("count", 2.0, "[17:2]", "0…010", None), ("mema_inc", 1.9, "[1]", "1", None), ("memb_inc", 1.9, "[0]", "1", None)]
    s = fieldbar(d, (0, 0), F)
    def brace(a, b, text, y=1.35):
        d.add(elm.Line(color=BLUE).at((s[a][0] + 0.05, y)).to((s[b][1] - 0.05, y)))
        d.add(elm.Line(color=BLUE).at((s[a][0] + 0.05, y)).to((s[a][0] + 0.05, y - 0.2)))
        d.add(elm.Line(color=BLUE).at((s[b][1] - 0.05, y)).to((s[b][1] - 0.05, y - 0.2)))
        note(d, ((s[a][0] + s[b][1]) / 2, y + 0.3), text, color=BLUE, fontsize=11)
    brace(0, 3, "buf_instruction (36 bits)")
    brace(4, 6, "pe_instruction (9 bits)")
    note(d, (-0.2, 0), "inst", color="black", fontsize=12, halign="right")
    note(d, (-0.2, -0.75), "bits", fontsize=9, halign="right")
    note(d, (9.0, -1.5), "READ INT16 0 0 | MAC INT16 | 3 1 1      (count holds repetitions − 1, so 3 is stored as 2)", color=GREY, fontsize=10)

# the chip, with exactly top.sv's wires
with fig("01", "chip", unit=2.0) as d:
    im = d.add(block("instruction_memory", right=["inst", "inst_valid", "advance_pointer"], w=3.6, h=3.2).at((0, 0)))
    ct = d.add(block("controller", left=["inst", "inst_valid", "inst_exec_begins"],
                     right=["pe_inst", "pe_inst_valid", "buf_inst", "buf_inst_valid"], w=6.8, h=4.2)
               .anchor("inst").at((im.inst[0] + 2.2, im.inst[1])))
    wire(d, im.inst, ct.inst, n=63)
    wire(d, im.inst_valid, ct.inst_valid)
    wire(d, ct.inst_exec_begins, im.advance_pointer)
    bf = d.add(block("buffer", left=["buf_inst", "buf_inst_valid", "output_data"], right=["matrix_data", "vector_data"], w=6.4, h=3.2)
               .anchor("buf_inst").at((ct.buf_inst[0] + 2.2, ct.buf_inst[1] - 2.6)))
    pe = d.add(block("processing_element  ×16", left=["pe_inst", "pe_inst_valid", "matrix_input", "vector_input"], right=["vector_output"], w=5.6, h=4.2)
               .anchor("pe_inst").at((bf.matrix_data[0] + 3.2, ct.pe_inst[1])))
    wire(d, ct.pe_inst, pe.pe_inst, n=9)
    wire(d, ct.pe_inst_valid, pe.pe_inst_valid)
    x1 = ct.buf_inst[0] + 0.9
    wire(d, ct.buf_inst, (x1, ct.buf_inst[1]), (x1, bf.buf_inst[1]), bf.buf_inst, n=36, label_seg=1)
    x2 = ct.buf_inst_valid[0] + 0.45
    wire(d, ct.buf_inst_valid, (x2, ct.buf_inst_valid[1]), (x2, bf.buf_inst_valid[1]), bf.buf_inst_valid)
    xa = bf.matrix_data[0] + 1.3
    wire(d, bf.matrix_data, (xa, bf.matrix_data[1]), (xa, pe.matrix_input[1]), pe.matrix_input, n=512, label_seg=1)
    xb = bf.vector_data[0] + 2.2
    wire(d, bf.vector_data, (xb, bf.vector_data[1]), (xb, pe.vector_input[1]), pe.vector_input, n=32, label_seg=1)
    ylow = bf.output_data[1] - 1.6
    xr = pe.vector_output[0] + 0.9; xl = bf.output_data[0] - 0.9
    wire(d, pe.vector_output, (xr, pe.vector_output[1]), (xr, ylow), (xl, ylow), (xl, bf.output_data[1]), bf.output_data, n=512, label_seg=2)
    note(d, ((xl + xr) / 2, ylow - 0.7), "output_data: the 16 PEs' vector_output, side by side")
    note(d, (im.inst[0] - 1.8, im.advance_pointer[1] - 1.9), "control", color=BLUE, fontsize=12)
    note(d, (ct.inst[0] + 2.8, ct.buf_inst_valid[1] - 1.35), "control", color=BLUE, fontsize=12)
    note(d, (bf.buf_inst[0] + 2.6, bf.output_data[1] - 1.25), "memory", color=BLUE, fontsize=12)
    note(d, (pe.pe_inst[0] + 2.8, pe.vector_input[1] - 1.35), "datapath", color=BLUE, fontsize=12)
