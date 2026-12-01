"""The teaching text of the chip explorer that is tied to the RTL: one entry per section of a
processing element (what it does, why it is there, which lines of the RTL make it) and one note
per standard cell. Numbers are never typed here: text uses {placeholders} that build.py fills from
the reports and from defines.sv, and a snippet is located by a pattern in the RTL, so the build
stops if the RTL no longer contains it.
"""

# Each snippet: (file, pattern of its first line, pattern of its last line). The last line is the
# first match at or after the first line.
PE_SECTIONS = [
    dict(
        id="opreg", title="Operand registers and operand isolation", short="Operand registers", stage="in",
        ff="2 x {in_bits} + {n_flags}",
        what=[
            "Two {in_bits}-bit registers, <code>m_q</code> and <code>v_q</code>, catch this PE's slice of the matrix word and the "
            "vector word as they come out of the memories. A <b>register</b> is a row of flip-flops: it copies its input at each "
            "rising clock edge and holds it for the whole cycle.",
            "Three more flip-flops remember what the multipliers need to know about the instruction: 8-bit lanes "
            "(<code>mul8</code>), 16-bit lanes (<code>mul16</code>), or a PASS (<code>is_pass</code>).",
        ],
        why=[
            "<b>Why a register here.</b> In synthesis the memories are empty boxes, and a path that starts at an empty box "
            "has no start time, so the tool cannot check it. With the operands held in registers of its own, the multiplier's "
            "paths start at a clock edge and get checked like every other path.",
            "<b>Why isolation.</b> Only MAC (multiply and accumulate) and PASS use the multipliers. For any other instruction "
            "the registers load zeros instead of the memory words (<code>do_mul ? matrix_input : '0</code>). If the inputs of "
            "the multipliers do not change, nothing inside them toggles, and logic that does not toggle burns no switching "
            "power on a product that would be thrown away.",
            "<b>Why <code>opd_valid</code> is part of it.</b> An idle controller sends all zeros, and all zeros happens to be "
            "the code for MAC. Without the valid bit the multipliers stayed busy whenever the chip was idle or in reset.",
        ],
        snippets=[("processing_element.sv", r"// opd_valid matters", r"^\s*end\s*$")],
    ),
    dict(
        id="lanes", title="Lane select: sign extension and PASS", short="Lane select", stage="mul", ff="0",
        what=[
            "A <b>lane</b> is one number packed side by side with others in the same word. A PE handles four 8-bit lanes "
            "(INT8), two 16-bit lanes (INT16) or one 32-bit lane (INT32).",
            "This logic cuts the two operands into lanes and <b>sign-extends</b> each lane to the width of the multiplier "
            "that serves it: it copies the lane's top bit leftwards, which keeps a two's-complement number's value.",
            "For PASS it replaces the matrix operand by the constant 1 in every lane, so the product is simply the vector lane.",
        ],
        why=[
            "<b>Why PASS goes through the multipliers.</b> PASS has to load the vector into the accumulator. Multiplying by 1 "
            "reuses the path the product already takes, so the accumulator needs no second way in.",
        ],
        snippets=[("processing_element.sv", r"assign va = v_q;", r"assign b3 = mb\[31:24\];")],
    ),
    dict(
        id="mult", title="Four shared multipliers", short="4 multipliers", stage="mul", ff="0",
        what=[
            "Four signed multipliers: <code>p0</code> is 32 x 32 bits, <code>p1</code> is 16 x 16, <code>p2</code> and "
            "<code>p3</code> are 8 x 8. Each mode uses them like this:",
            "TABLE",
            "The low bits of each product are that lane's product, and the last line packs them back into one 64-bit word.",
        ],
        why=[
            "<b>Why four and not seven.</b> The direct design has one 32 x 32 multiplier for INT32, two 16 x 16 for INT16 and "
            "four 8 x 8 for INT8: seven multipliers, of which at most four work at any time. Here the big multipliers double as "
            "the small ones. A sign-extended 8-bit number fed to the 32-bit multiplier still gives the right low 16 bits.",
            "Multipliers are where a PE's logic goes. We cannot give this section its own area (see the note under the drawing), "
            "but the worst path of the whole chip starts at a register that the tool placed inside one of these multipliers and "
            "runs through four full adders in a row.",
        ],
        snippets=[("processing_element.sv", r"assign p0 = a0 \* b0;", r"mul16 \? \{p1, p0\[31:0\]\}")],
    ),
    dict(
        id="pipe", title="Product registers (the pipeline)", short="Product registers", stage="mul",
        ff="{acc_bits} x ({lat} - 1)",
        what=[
            "{rows_txt} of {acc_bits}-bit registers, all written after the multiply. <code>LAT</code> = {lat} is the number of "
            "cycles from \"operands arrive\" to \"accumulator updated\".",
            "Only the first row is needed for the design to be correct. The others are spare registers placed where the "
            "synthesis tool can use them.",
        ],
        why=[
            "<b>Why they are written at the multiplier's output.</b> A multiply is too slow for one {period} ns cycle. "
            "<b>Retiming</b> is a synthesis step that moves flip-flops backwards or forwards through logic without changing what "
            "the circuit computes. Given spare rows at the output, the tool pulls them back into the middle of the multipliers "
            "and so spreads one multiply over {cycles_txt}.",
            "<b>What the reports show.</b> The RTL of one PE declares {rtl_ff} flip-flop bits. The synthesized PE has "
            "{pe_seq_cells} sequential cells. A cut through the middle of a multiplier crosses more wires than its output has, "
            "so a register moved there becomes several. The worst path starts at one of them: its name, "
            "<code>{start_short}</code>, was made up by the tool.",
        ],
        snippets=[("processing_element.sv", r"localparam int AW = `PE_ACCUMULATION_BITWIDTH;", r"assign prod_q = ")],
    ),
    dict(
        id="adder", title="Lane adder (67 bits)", short="Lane adder", stage="commit", ff="0",
        what=[
            "Adds the product to the accumulator, lane by lane. It is one adder: the 64 bits, plus one extra bit between "
            "each pair of 16-bit segments.",
            "An extra bit of 1 lets a carry travel on into the next segment. An extra bit of 0 swallows the carry, which "
            "ends a lane there. The mode decides which extra bits are 1.",
        ],
        why=[
            "<b>Why one adder.</b> The three modes need the same adder with the carry chain cut in different places. Cutting "
            "it with three extra bits costs far less than building one adder per mode and choosing among them.",
        ],
        snippets=[("processing_element.sv", r"function automatic logic \[63:0\] add_lanes", r"endfunction")],
    ),
    dict(
        id="rnd", title="Rounder (RND)", short="Rounder", stage="commit", ff="0",
        what=[
            "RND divides every lane of the accumulator by 2<sup>s</sup> and rounds to the nearest whole number, with ties going "
            "to the even one.",
            "The division is an arithmetic shift right by s, built as five stages that shift by 1, 2, 4, 8 and 16 (each stage "
            "is used or skipped by one bit of s). A bit that would come from above the lane's top is the lane's sign bit instead.",
            "The bits shifted out decide the rounding: the first one out is the <b>round bit</b>, the OR of the rest is the "
            "<b>sticky bit</b>. Round up if more than half was lost, or exactly half and the result is odd.",
        ],
        why=[
            "<b>Why one copy.</b> One shifter serves all three lane widths by choosing, bit by bit, whether the next bit up "
            "belongs to the same lane. It also reuses the lane adder's function to add the final 1.",
        ],
        snippets=[("processing_element.sv", r"function automatic logic \[63:0\] round_lanes", r"endfunction")],
    ),
    dict(
        id="clamp", title="Clamp (OUT)", short="Clamp", stage="commit", ff="0",
        what=[
            "An accumulator lane is twice as wide as an output lane. OUT squeezes each lane into the output width. A value "
            "that does not fit becomes the largest or smallest value that does (for INT8: 127 or -128). This is called "
            "<b>saturation</b>.",
        ],
        why=[
            "<b>Why clamp and not just cut.</b> Dropping the top bits of a number that is too big wraps it around to a wrong, "
            "often negative, value. Saturating keeps the result as close to the true one as the width allows.",
        ],
        snippets=[("processing_element.sv", r"end else if \(c_out\) begin", r"endcase")],
    ),
    dict(
        id="acc", title="Accumulator and the choice of its next value", short="Accumulator", stage="commit",
        ff="{acc_bits}",
        what=[
            "<code>acc</code> is the {acc_bits}-bit register that holds the running sum. One block of logic works out its next "
            "value: the rounded value for RND, <code>acc + product</code> for MAC, the product for PASS, zero for CLR, and its "
            "present value for anything else.",
            "It has an asynchronous reset: <code>rst_n</code> = 0 forces it to zero without waiting for a clock edge. That is "
            "why its flip-flops are the DFFR cell, the flip-flop with a reset pin.",
        ],
        why=[
            "<b>Why this is where the worst path ends.</b> Everything upstream funnels into this register, and the last gate "
            "before it is the multiplexer that picks one of the five candidates. The worst path in the report ends at a "
            "DFFR through a MUX2, which fits this register (the output register and the decode registers are the only "
            "other flip-flops with a reset).",
        ],
        snippets=[("processing_element.sv", r"^\s*always_comb begin", r"acc_next = add_lanes\(acc, prod_q, c_mode\);"),
                  ("processing_element.sv", r"acc <= '0;", r"acc <= acc_next;")],
    ),
    dict(
        id="out", title="Output register", short="Output register", stage="commit", ff="{out_bits}",
        what=[
            "<code>out</code> is a {out_bits}-bit register. OUT writes the clamped lanes into it and CLR clears it. Its "
            "output is the port <code>vector_output</code>, this PE's {out_bits}-bit slice of the word written to the "
            "output memory.",
        ],
        why=[
            "<b>Why a register.</b> The output memory is written some cycles after the OUT instruction. The buffer delays "
            "each WRITE by the same number of cycles the PEs take, so the address and this register's value arrive together.",
        ],
        snippets=[("processing_element.sv", r"assign vector_output = out;", r"assign vector_output = out;"),
                  ("processing_element.sv", r"end else if \(c_pass\) begin", r"// anything else")],
    ),
    dict(
        id="decode", title="Instruction decode registers", short="Decode registers", stage="ctl",
        ff="{n_cflags} + {mode_bits} + {value_bits}",
        what=[
            "The instruction that acts on the accumulator reaches the PE one cycle early. The PE decodes it at once and "
            "stores the result: five flags (<code>c_rnd</code>, <code>c_mac</code>, <code>c_out</code>, <code>c_pass</code>, "
            "<code>c_clr</code>), the mode and the shift amount.",
        ],
        why=[
            "<b>Why decode a cycle early.</b> In the cycle the instruction acts, its flags then come straight out of "
            "flip-flops inside the PE. Otherwise a path would start at a register in the controller, cross into the PE, go "
            "through the decode logic and then through the adder or rounder, all in one cycle. Retiming cannot fix that "
            "for us, because it does not move registers across a module boundary.",
            "<b>Isolation again.</b> The mode is stored only for instructions that use it and the shift amount only for RND. "
            "Otherwise both stay 0, so the rounder's shifter does not toggle when nothing uses it.",
        ],
        snippets=[("processing_element.sv", r"// The instruction that acts this cycle", r"^\s{4}end\s*$")],
    ),
]

MULT_TABLE = [
    ("multiplier", "INT32", "INT16", "INT8"),
    ("p0, 32 x 32", "the one lane", "lane 0", "lane 0"),
    ("p1, 16 x 16", "", "lane 1", "lane 1"),
    ("p2, 8 x 8", "", "", "lane 2"),
    ("p3, 8 x 8", "", "", "lane 3"),
]

CHIP_BLOCKS = dict(
    pe=dict(
        title="Processing element (PE)",
        what=[
            "A PE is the part that computes. It takes its own {in_bits}-bit slice of the matrix word and the shared vector "
            "word, multiplies them lane by lane, and adds the products into its accumulator. Later instructions round the "
            "sum, clamp it and hand it to the output memory.",
            "All {pe_count} PEs are identical copies. <code>top.sv</code> makes them in a loop and gives each a different slice "
            "of the {mem0_bits}-bit matrix word, so one instruction does {pe_count} multiply-accumulates at once.",
        ],
        snippets=[("top.sv", r"for \(i = 0; i < `PE_COUNT; i\+\+\) begin : g_pe", r"^\s{8}end\s*$")],
    ),
    glue=dict(
        title="Controller, buffer and program counter",
        what=[
            "Everything in <code>top</code> that is not a PE. The <b>controller</b> takes one instruction at a time, repeats "
            "it <code>count</code> times while stepping the memory addresses, and sends the PE half of the instruction down a "
            "row of registers so that it reaches the PEs in step with the data. The <b>buffer</b> turns addresses into "
            "memory reads, picks the vector element out of the word it gets back, and delays each write until the PEs' "
            "results are ready. The <b>program counter</b> walks through the instruction memory.",
            "The synthesis tool dissolved these three modules into <code>top</code>, so the reports give one area for all "
            "of them together.",
        ],
        snippets=[("controller.sv", r"logic \[PW\*\(LAT\+1\)-1:0\] pe_pipe;", r"assign pe_inst_valid = ")],
    ),
    mem=dict(
        title="Memories (black boxes)",
        what=[
            "Four memories: the instruction memory, the matrix memory (MEM0), the vector memory (MEM1) and the output "
            "memory (MEM2). In synthesis each is an empty module: the tool sees its pins and nothing inside.",
            "So the reports count <b>zero area</b> for them, and the only power they show is the switching of the wires the "
            "memories drive. The dashed boxes here are placeholders. Their size means nothing. Real memories of these "
            "sizes would be far larger than all the logic on this page.",
        ],
        snippets=[("buffer.sv", r"\) u_matrix_mem \(", r"^\s{4}\);\s*$")],
    ),
)

# One short note per cell, in the voice of the lecture. Generic text (the networks as formulas, the
# gate order that was found, the rows) is generated in build.py from the netlist.
CELL_NOTES = {
    "INV": "The degenerate case of Lecture 2: one PMOS up, one NMOS down, one poly line through both. Every other cell is this idea with more transistors.",
    "NAND2": "NMOS in series pull down only when both inputs are 1. PMOS in parallel pull up when either is 0. The two NMOS share one piece of diffusion (n1) that needs no contact: nothing else connects to it.",
    "NOR2": "The dual of the NAND: now the PMOS are in series and the NMOS in parallel. PMOS conduct worse than NMOS, so a series PMOS stack makes NOR the slower of the two for the same size.",
    "AOI21": "This is the gate Lecture 4 draws step by step (there the inputs are called A, B, C). The order found here is the lecture's order B A C read right to left; both are valid Euler paths.",
    "OAI21": "The dual of AOI21. In the n row the node between the OR pair and the last transistor ends up on both sides of the output, so its two ends are joined by a metal strap. The strap runs below the row, where no GND contact is in its way.",
    "OAI22": "Two OR pairs in series. One gate order makes both rows a single unbroken strip, which is exactly what the Euler-path rule in step 3 looks for.",
    "OAI211": "An OAI21 with one more input in series. Four gates, still one stage, still one strip of each diffusion.",
    "XNOR2": "CMOS cannot make XNOR in one stage, because a single stage can only pull down when inputs are high. So it is two stages: a NAND, then an OR-AND-INVERT that uses A, B and the NAND's output. The NAND's output reaches the second stage through the poly line labelled nd.",
    "XOR2": "The mirror image of the XNOR: a NOR first, then an AND-OR-INVERT.",
    "MUX2": "Z = S ? B : A. An inverter makes !S, an AND-OR-INVERT picks A or B, and an output inverter restores the polarity. Three stages; the diffusion breaks where neighbouring stages have no net in common.",
    "FA": "The mirror adder, the classic full adder from the VLSI textbooks (it is not drawn in the EE271 slides). Carry is a majority vote, and majority is its own dual, so the pull-up network of the carry gate has the same shape as the pull-down network instead of the dual shape. The sum gate reuses the inverted carry. A multiplier is mostly a tree of these.",
    "HA": "A full adder without the carry input: the carry is A AND B, the sum is A XOR B.",
    "DFF": "Lecture 6 builds a flip-flop from two latches. Here each latch is a transmission gate (an NMOS and a PMOS side by side, switched by CK and its inverse), an inverter, and a keeper that holds the value while the gate is closed. The master latch is open while CK is 0, the slave while CK is 1, so D only gets through on the rising edge. Toggle CK and D below to watch it.",
    "DFFR": "The same flip-flop with an asynchronous reset: the master's inverter and the slave's keeper become NANDs with RN. RN = 0 forces Q to 0 at once, whatever the clock is doing. Registers with a reset, such as the accumulator, are built from this cell.",
    "DFFS": "The mirror image of DFFR: an asynchronous set. The master's keeper and the slave's inverter become NANDs with SN, so SN = 0 forces Q to 1 at once. The synthesis tool uses it where retiming moved a reset register through an inverting gate: a bit that must reset to 0 after the gate has to start at 1 before it.",
    "OAI222": "Three OR pairs in series: twelve transistors in one stage. The pull-down network is three parallel pairs stacked, the pull-up network three series pairs side by side.",
    "CLKBUF": "The same two inverters as BUF. The library keeps a separate cell for buffers meant for clock-like signals.",
    "BUF": "Two inverters in a row. Logically it does nothing; electrically the second inverter can be large and drive a long wire.",
    "AND2": "CMOS stages invert, so AND is a NAND followed by an inverter.",
    "OR2": "CMOS stages invert, so OR is a NOR followed by an inverter.",
}

FAMILY_NOTE = {
    "twostage": "A single CMOS stage always inverts, so AND and OR are built as a NAND or NOR followed by an inverter.",
    "nand": "NMOS in series, PMOS in parallel. More inputs make the NMOS stack taller and the pull-down slower.",
    "nor": "PMOS in series, NMOS in parallel. More inputs make the PMOS stack taller and the pull-up slower.",
    "aoi": "AND-OR-INVERT: AND terms are NMOS in series, the OR between them is those series branches in parallel, and the single stage inverts.",
    "oai": "OR-AND-INVERT: OR terms are NMOS in parallel, the AND between them puts those groups in series, and the single stage inverts.",
}

# What the stepper says at each of the lecture's five steps.
STEPS = [
    ("Power rails", "Choose directions for the layers and put the power lines in the top metal layer: Vdd along the top, GND along the bottom."),
    ("Two rows", "Cluster PMOS with PMOS and NMOS with NMOS: one line of p-diffusion near Vdd, one line of n-diffusion near GND."),
    ("Shared order", "Arrange the transistors so that neighbours share a source or drain. Each red stub crossing a diffusion line is one transistor; the names between stubs are the nets on the shared diffusion."),
    ("Line up the gates", "The same order was chosen for both rows, so the PMOS and NMOS of one input sit in the same column and one straight poly line serves both."),
    ("Connect", "Black dots are contacts. Blue metal ties the diffusion to the rails, joins pieces of the same net, and brings out the output."),
]
