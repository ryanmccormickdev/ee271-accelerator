# Lecture 08 · Making it better

> **Level:** the Part 3 design, one change at a time. This is the lecture the oral exam is mostly about.
> **You arrive with:** all of the Part 2 RTL (lectures 01 to 06) · lecture 05's pipeline and cycle count · lecture 07's slack, empty boxes, retiming, counted power, figure of merit and bottom-up synthesis
> **You leave with:** each optimization as a diff: what changed, what it did to the figure of merit, and why · a row of registers written as one wide register · `logic signed` · four multipliers doing the work of seven · an adder whose carries can be stopped · flags decoded one cycle early · operand isolation · what the valid bit fixed · what was tried and dropped

## The problem

The Part 2 design scored a figure of merit of **708**. Full credit needs 100
or less. The design you submitted scores **40.2**. Five changes lie between
those two numbers, and one of them made the score *worse* before the next ones
made it better.

![Six horizontal bars, one per step, with the figure of merit at the end of each. Part 2 design at 2.0 ns: 708. Step 1, shorter clock, 1.5 ns: 517. Step 2, pipeline, one rounder, four multipliers, 2.2 ns: 710, drawn in red. Step 3, decode in the PE, 3 stages, 1.3 ns: 316. Step 4, operand isolation, 1.25 ns: 168. Step 5, valid bit, 1.24 ns, final: 40.2, drawn in blue. A dashed vertical line marks 100, full credit at or below this line. Only the last bar is left of it.](fig/08/fom-steps.svg)

Every bar is a whole-chip synthesis at 16 PEs that met timing. An examiner
can point at any one of them and ask three things:

1. **What changed in the RTL?**
2. **What did it do to the figure of merit?**
3. **Why?**

So every section below has the same four parts: the problem (a number or a
line from a report), the idea, the RTL, and the result with its reason.

**This lecture is two sittings.** Sections 1 to 5 are about time: getting the
clock period down honestly (about 35 minutes). Sections 6 to 10 are about
power, and what was tried and dropped (about 20 minutes). There is a marked
stopping place between them.

The RTL of each step is kept in `part2/p3_steps/`, in folders `s1_base` to
`s8_valid`. `s1_base` is the Part 2 design of lecture 06. `s8_valid` is the
final design, the same files as `part2/optimized_verilog/logical/`. All line
numbers in this lecture are in the final files. The numbers are from
`docs/experiments.md`, where every run has a row.

One reminder from lecture 07. The figure of merit is

**(total time)^2.3 × area × counted power × 10⁻¹⁵**

where total time is cycles × clock period, and **counted power** is switching
power plus leakage power. Time carries the exponent, so a shorter clock period
is worth more than the same percentage of area or power.

## 1. Step 1: a shorter clock, and what it hid

**The problem.** The handout's clock period is 2.0 ns. Nothing says the design
needs that long.

**The change.** No RTL. The same Part 2 files were synthesized at 1.5 ns. One
line was added to the script, `set_dont_touch` on the output memory, because
the tool was deleting it (lecture 07, section 4).

**The result.** 708 → **517**, 27% better.

| | period | area (µm²) | counted power (mW) | FoM |
|---|---|---|---|---|
| Part 2 design | 2.0 ns | 182,295 | 43.56 | 708 |
| same RTL | 1.5 ns | 187,730 | 59.82 | 517 |

**Why.** The period fell by 25%, so the time term fell to 0.75^2.3 = 0.52 of
what it was. Against that, power rose by 37%: every wire changes more often
when the clock is faster, and the tool used bigger gates to make the paths
fit. Area rose 3%. 0.52 × 1.03 × 1.37 = 0.73.

At 1.0 ns the same RTL missed timing by 0.36 ns, so that looked like the
limit: about 1.4 ns.

**What it hid.** Lecture 07, section 4: the memories are empty boxes in
synthesis, and a path that starts at an empty box's output has no starting
time, so the tool does not check it. In the Part 2 PE, `matrix_input` and
`vector_input` come straight from the memories, go through a multiplier and
an adder, and end at `acc`. That is the longest path in the chip, and **"timing
met at 1.5 ns" never included it.** The power report said the same thing in
its own way: 44 of the 56 mW of switching power was filed under "clock
network", because the tool could not tell what those wires were.

So 517 is the number the staff's flow reports for the Part 2 RTL, and it is
the baseline everything below is compared with. It is also a number that a
real chip could not have run at. The next step pays that debt.

## 2. Step 2a: registers in front of the multiplier and behind it

**The problem.** The multiplier is not timed, and when it is timed it will not
fit in one short cycle together with the adder.

**The idea.** Lecture 05 called the chip a short pipeline: the buffer stage,
then the PE stage, with registers between. Cut the PE stage into more stages.
Put a register where the operands come in, and another where the products
come out:

```
Part 2:   memory ─────────────► multiply ─► add ─► acc
Step 2:   memory ─► [m_q, v_q] ─► multiply ─► [prod_q] ─► add ─► acc
```

Now the multiplier sits between two flip-flop rows that live in the PE. Its
path has a start and an end, so the tool checks it, and the adder is in a
cycle of its own.

**The RTL in the PE.** The operand registers are lines 46 and 54 to 56 of
`processing_element.sv`. Here they are as step 2 first wrote them:

```systemverilog
logic [`PE_INPUT_BITWIDTH-1:0] m_q, v_q;

always_ff @(posedge clk) begin
    m_q <= matrix_input;
    v_q <= vector_input;
end
```

Two 32-bit registers, lecture 02's simplest kind: no reset, no `if`. The
multiplier's operands are `m_q` and `v_q` from here on, never the input ports.
The products go into a register called `prod_q` (in the final file it is the
last row of `prod_pipe`, section 5), and the MAC line becomes "`acc` plus
`prod_q`".

**The instruction has to arrive later too.** A MAC's operands now take two
more cycles to reach the adder. The instruction that says "add" must be
delayed by the same amount, or the PE would add the wrong product. The
controller does that with a row of registers (`controller.sv`, lines 65 to
78):

```systemverilog
localparam int PW = `PE_OPCODE_BITWIDTH + `PE_MODE_BITWIDTH + `PE_VALUE_BITWIDTH;

logic [PW*(LAT+1)-1:0] pe_pipe;     // stage k is bits [PW*k +: PW]
logic [LAT:0]          pe_vld_pipe;

always_ff @(posedge clk, negedge rst_n) begin
    if (!rst_n) begin
        pe_pipe     <= '0;
        pe_vld_pipe <= '0;
    end else begin
        pe_pipe     <= {pe_pipe[PW*LAT-1:0], cur.pe_instruction};
        pe_vld_pipe <= {pe_vld_pipe[LAT-1:0], buf_inst_valid};
    end
end
```

Three things are new here.

- **`localparam`** is a named constant, worked out once and fixed. `PW` is
  2 + 2 + 5 = 9, the width of a PE instruction.
- **`LAT`** is a parameter (lecture 03) that `top.sv` sets in one place, line
  31, and passes to the controller, the buffer and every PE with
  `#(.LAT(LAT))`. It means "how many cycles a PE takes from the cycle its
  operands arrive to the cycle its accumulator is written". Step 2 used 2.
  The final design uses 3.
- **A row of registers written as one wide register.** With `LAT` = 3,
  `pe_pipe` is 9 × 4 = 36 flip-flops: four 9-bit **stages**, stage 0 in bits
  8 to 0, stage 1 in bits 17 to 9, and so on. Read the right-hand side as
  lecture 03's concatenation: the old stages 0 to 2 (`pe_pipe[26:0]`) on the
  left, the new instruction on the right. So at every clock edge each stage
  takes the value of the stage below it, and stage 0 takes the instruction
  the controller is running. An instruction moves up one stage per cycle.
  `pe_vld_pipe` does the same for the valid bit, one bit per stage.

Stage 0 is exactly the Part 2 `pe_inst` register of lecture 04: the PE half,
one cycle behind the buffer half. The higher stages are that same instruction
one, two and three cycles later. Which stage each wire is tapped from is
section 5's subject.

**The WRITE moves too.** In Part 2 the buffer wrote MEM2 one cycle after the
`WRITE` (lecture 03's `wr_pending`). The PEs' `OUT` result now appears `LAT`
cycles later than it used to, so the write waits in the same kind of row
(`buffer.sv`, lines 41 to 57): `wr_pipe` and `wr_addr_pipe`, with
`wr_pending = wr_pipe[LAT]`. The write happens 1 + `LAT` cycles after the
`WRITE` is on `buf_inst`.

**What it cost in cycles.** Every test now takes 2 more cycles: 16,442,
8,250 and 4,154 instead of 16,440, 8,248 and 4,152. Section 5 shows where the
2 comes from. Out of 28,840 cycles it is nothing.

**The result, by itself.** Worse. Synthesized at 1.5 ns, this step alone was
25% bigger and used 26% more counted power than step 1, and it *failed*
timing by 0.17 ns. That is the debt being paid: the tool now has to make a
32 × 32 multiplier fit between two registers, and it does that with bigger,
hungrier gates. No figure of merit counts for this run, because it did not
meet timing. The next two changes are what make the pipeline affordable.

## 3. Step 2b: one rounder instead of seven

**The problem.** Lecture 06 counted seven copies of `round_lane` in a PE (four
for INT8, two for INT16, one for INT32). The three tests never run `RND`, but
the specification requires it, so it must stay. For the score it is pure cost.

**The idea.** All three modes do the same thing to the same 64 bits of `acc`:
shift each lane right, look at what fell off, add 1 if it rounds up. Only the
lane boundaries differ. So build the shifter once, 64 bits wide, and tell it
where the lanes end.

**The RTL.** The function `round_lanes` (lines 133 to 181) replaces
`round_lane`. It treats `acc` as four 16-bit **segments**. A lane is one
segment in INT8, two in INT16, four in INT32. You do not need its insides
line by line. You need its three parts:

1. **Shift.** A shift by *s* is done as optional shifts by 1, 2, 4, 8 and 16,
   one for each bit of *s*. A bit that would come from beyond the top of its
   own lane is replaced by that lane's sign bit.
2. **Decide.** For each lane it finds the first bit shifted out (the round
   bit) and whether any lower bit was 1 (the sticky bit), and from those,
   lecture 06's rule: more than half rounds up, exactly half goes to the even
   neighbour.
3. **Add 1** to each lane that rounds up, with the adder of section 4.

**The result.** About 2% less area and power at the same 1.5 ns target. Small,
because the rounder was never the big part of a PE.

## 4. Step 2c: four multipliers do the work of seven

**The problem.** Lecture 06, section 12: a PE has seven multipliers (four
8 × 8, two 16 × 16, one 32 × 32), all wired to the same input bits. In any
one mode most of them compute products that the MUX throws away. They cost
area all the time and switching power all the time.

**The idea.** A big multiplier can do a small multiplication. −3 × 5 is −15
whether the two numbers are written in 8 bits or in 32. So let the 32 × 32
multiplier also serve lane 0 of INT16 and lane 0 of INT8, and let a 16 × 16
multiplier also serve lane 1 of INT8:

![A table drawn as boxes. Rows are the four multipliers: p0, 32 by 32; p1, 16 by 16; p2, 8 by 8; p3, 8 by 8. Columns are the modes. INT32: p0 serves the one lane; the results of p1, p2 and p3 are not used. INT16: p0 serves lane 0, p1 serves lane 1; p2 and p3 are not used. INT8: p0 serves lane 0, p1 lane 1, p2 lane 2, p3 lane 3. Below: a small lane in a big multiplier has both operands sign-extended to the multiplier's width, and the low bits of its product are the lane's product. Part 2 had 4 plus 2 plus 1, 7 multipliers.](fig/08/four-multipliers.svg)

**The RTL**, lines 76 to 101 (the comment above them is this same table):

```systemverilog
logic signed [31:0] a0, b0;
logic signed [15:0] a1, b1;
logic signed [7:0]  a2, b2, a3, b3;
logic signed [63:0] p0;
logic signed [31:0] p1;
logic signed [15:0] p2, p3;

assign a0 = mul8 ? 32'($signed(va[7:0]))   : mul16 ? 32'($signed(va[15:0])) : va;
assign b0 = mul8 ? 32'($signed(mb[7:0]))   : mul16 ? 32'($signed(mb[15:0])) : mb;
assign a1 = mul8 ? 16'($signed(va[15:8]))  : va[31:16];
assign b1 = mul8 ? 16'($signed(mb[15:8]))  : mb[31:16];
assign a2 = va[23:16];
assign b2 = mb[23:16];
assign a3 = va[31:24];
assign b3 = mb[31:24];

assign p0 = a0 * b0;
assign p1 = a1 * b1;
assign p2 = a2 * b2;
assign p3 = a3 * b3;

assign prod = mul8  ? {p3, p2, p1[15:0], p0[15:0]} :
              mul16 ? {p1, p0[31:0]}               : p0;
```

Read it in four pieces.

- **`logic signed`.** Lecture 06 wrote `$signed(...)` around a slice every
  time it wanted a two's-complement number. Here the *names* are declared
  signed, once, so `a0 * b0` is a signed multiply with no `$signed` on that
  line.
- **Four `*`.** Four multipliers: `p0` is 32 × 32, `p1` is 16 × 16, `p2` and
  `p3` are 8 × 8. There is no other `*` in the file.
- **The operands.** `va` is the vector operand (`v_q`). `mb` is the matrix
  operand (`m_q`, except for PASS, below). `mul8` and `mul16` are one-bit
  flags: "this is INT8", "this is INT16"; neither means INT32. Take `a0`. In
  INT32 it is all of `va`. In INT16 it is lane 0, `va[15:0]`, sign-extended
  to 32 bits (lecture 06's cast). In INT8 it is `va[7:0]`, sign-extended.
  `a1` is lane 1: the top half in INT16, the second byte in INT8. `a2` and
  `a3` are the top two bytes, which only INT8 uses as lanes.
- **Putting the products back.** `prod` has lecture 06's accumulator layout.
  In INT8 the four 16-bit lane products are `p3`, `p2`, the low 16 bits of
  `p1` and the low 16 bits of `p0`. In INT16 they are `p1` and the low 32
  bits of `p0`. In INT32 the product is `p0`.

**Why the low bits are the right answer.** Sign extension does not change a
number, so the big multiplier multiplies the same two numbers and gets the
same product, written with more bits. Two 8-bit numbers have a product that
fits in 16 bits. The wider result is that product sign-extended, so its low
16 bits are the product itself.

Here it is in the recorded run (2 PEs, INT16, lecture 00's example). In cycle
10 PE 0 multiplies the vector element −1 by the matrix elements 2 and 0:

| | value | as bits |
|---|---|---|
| `va` | −1, −1 | `FFFF_FFFF` |
| `mb` | 2, 0 | `0002_0000` |
| `a0`, `b0` (lane 0, sign-extended to 32) | −1, 0 | `FFFF_FFFF`, `0000_0000` |
| `p0` | 0 | 64 zeros |
| `a1`, `b1` (lane 1) | −1, 2 | `FFFF`, `0002` |
| `p1` | −2 | `FFFF_FFFE` |
| `prod` = `{p1, p0[31:0]}` | −2, 0 | `FFFF_FFFE_0000_0000` |

Those are the two products lecture 05's table adds in that tile: 2 → 0 and
6 → 6.

**PASS, done with the multipliers.** Line 84:

```systemverilog
assign mb = !is_pass ? m_q : mul8 ? 32'h01010101 : mul16 ? 32'h00010001 : 32'h00000001;
```

For PASS the matrix operand is replaced by the number 1 in every lane.
Vector × 1 is the vector, sign-extended to the accumulator's lane width by
the multiplier. That is exactly what PASS must put in `acc`, so the separate
sign-extending wires of lecture 06 are gone and PASS is one more input of
the same path.

**One adder, with carries that can be stopped.** Part 2 had seven adders, one
per lane per mode. The function `add_lanes` (lines 121 to 129) is one:

```systemverilog
cross_inner  = (mode != `MODE_INT8);                              // segment 0 -> 1 and 2 -> 3
cross_middle = (mode != `MODE_INT8) && (mode != `MODE_INT16);     // segment 1 -> 2
sum = {x[63:48], cross_inner, x[47:32], cross_middle, x[31:16], cross_inner, x[15:0]}
    + {y[63:48], 1'b0,        y[47:32], 1'b0,         y[31:16], 1'b0,        y[15:0]};
add_lanes = {sum[66:51], sum[49:34], sum[32:17], sum[15:0]};
```

It is a single 67-bit `+`: the 64 bits, with one extra bit slipped in between
each pair of 16-bit segments. The extra bit decides what happens to a carry
coming up out of the segment below it:

| extra bit in `x` | extra bit in `y` | carry arrives | the extra position becomes | carry goes on? |
|---|---|---|---|---|
| 0 | 0 | 1 | 1 | no: it stops here |
| 1 | 0 | 1 | 0 | yes: 1 + 1 = 10 in binary |

In INT8 all three extra bits are 0, so no carry crosses and the adder behaves
as four separate 16-bit adders. In INT16 the two inner ones are 1 and the
middle one is 0: two 32-bit adders. In INT32 all three are 1: one 64-bit
adder. The last line throws the three extra sum bits away. The rounder's
"add 1" (section 3) calls the same function.

**The result.** Compared at the same 1.5 ns target, the four-multiplier design
was **26% smaller and used 42% less counted power** than the seven-multiplier
one. By lecture 06's rough count the multipliers went from 1,792 units to
1,024 + 256 + 64 + 64 = 1,408, and the adders from 192 bits to 67.

Both of those runs still failed timing at 1.5 ns. The period at which step 2
(all three changes together) honestly meets timing is **2.2 ns**:

| | period | area (µm²) | counted power (mW) | FoM |
|---|---|---|---|---|
| step 1 | 1.5 ns | 187,730 | 59.82 | 517 |
| step 2 | 2.2 ns | 194,162 | 32.90 | **710** |

**Why the score got worse: 517 → 710, 37% worse.** Power nearly halved. But
the period went from 1.5 to 2.2 ns, and (2.2 / 1.5)^2.3 = 2.4. Time carries
the exponent, so it won.

And why 2.2 ns? Not because the design became slower. Because for the first
time the multiplier is being timed. 517 was measured with the longest path
unchecked. 710 is the first number in this lecture that a real chip could
run at. Say that sentence in the exam if you are asked about this step.

## 5. Step 3: decode inside the PE, and a deeper pipeline

**The problem.** The timing report of step 2 named its worst path. It started
at a register **in the controller**: the copy of the PE instruction that step
2 sent to the multipliers (it was called `mul_inst`, stage 1 of the row).
From there it crossed into a PE, was decoded into "is this INT8, INT16, or
PASS", chose the operands, and went through the whole multiplier to the
product register. All in one cycle.

![Two rows of boxes. Top row, in red, titled step 2, the path the tool could not make fast: an instruction register in the controller, then a dashed vertical line marked module boundary, then decode of mode and PASS, then choose operands, then the 32 by 32 multiplier, then the product register, all joined by one thick red arrow. Caption: one clock cycle has to cover all of this; retiming may move a register through logic but not across the dashed line. Bottom row, in blue, titled step 3, the PE keeps its own registered copy of what the multiplier needs: the same instruction register and boundary, then the decode, then a new blue register holding mul8, mul16 and is_pass inside the PE, then choose operands, the multiplier and the product register joined by a thick blue arrow that starts at the new register. Caption: now the long path starts at a register inside the PE. Each arrow has a slash with its width: 9 bits for the instruction, 3 for the decoded flags, 2 times 32 for the two operands, 64 for the product.](fig/08/worst-path.svg)

Retiming (lecture 07, section 5) would normally fix a lopsided path like that
by moving a register. It could not: **retiming does not move a register
across a module boundary**, and this register was in the controller while
the logic was in the PE.

**The idea.** If the tool may not move the register into the PE, write the
register in the PE. Each PE keeps its own registered copy of the few facts
about the instruction that its arithmetic needs. Then every long path starts
at a flip-flop inside the PE, where retiming is free to work. And give
retiming more to work with: one more row of product registers.

**The RTL, part 1: the multiplier's flags.** Lines 47 and 54 to 60 (shown
here as step 3 wrote them; section 6 adds to the first four lines):

```systemverilog
logic mul8, mul16, is_pass;

always_ff @(posedge clk) begin
    m_q     <= matrix_input;
    v_q     <= vector_input;
    mul8    <= (opd_inst.mode == `MODE_INT8);
    mul16   <= (opd_inst.mode == `MODE_INT16);
    is_pass <= (opd_inst.opcode == `PE_PASS_OPCODE) && (opd_inst.value == `PE_PASS_VALUE);
end
```

`opd_inst` is a new input port (line 12): **the instruction whose operands
are on `matrix_input` and `vector_input` in this cycle.** It is stage 0 of
the controller's row. The three flags are registered at the same edge as the
operands, so in the next cycle the multiplier has its operands and its
"which mode" bits side by side, all from local flip-flops. `mul8`, `mul16`
and `is_pass` in section 4's code are these three flip-flops.

**The RTL, part 2: the action flags.** The big `always_comb` of lecture 06
decided what to do by looking at `pe_inst` directly. Now the PE gets
`pe_inst` **one cycle early** and registers the decision (lines 184 to 207,
again as step 3 wrote them):

```systemverilog
logic                           c_rnd, c_mac, c_out, c_pass, c_clr;
logic [`PE_MODE_BITWIDTH-1:0]   c_mode;
logic [`PE_VALUE_BITWIDTH-1:0]  c_shift;

always_ff @(posedge clk, negedge rst_n) begin
    if (!rst_n) begin
        {c_rnd, c_mac, c_out, c_pass, c_clr} <= '0;
        c_mode  <= '0;
        c_shift <= '0;
    end else begin
        c_rnd   <= pe_inst_valid && (pe_inst.opcode == `PE_RND_OPCODE);
        c_mac   <= pe_inst_valid && (pe_inst.opcode == `PE_MAC_OPCODE) && (pe_inst.value == `PE_MAC_VALUE);
        c_out   <= pe_inst_valid && (pe_inst.opcode == `PE_MAC_OPCODE) && (pe_inst.value == `PE_OUT_VALUE);
        c_pass  <= pe_inst_valid && (pe_inst.opcode == `PE_MAC_OPCODE) && (pe_inst.value == `PE_PASS_VALUE);
        c_clr   <= pe_inst_valid && (pe_inst.opcode == `PE_MAC_OPCODE) && (pe_inst.value == `PE_CLR_VALUE);
        c_mode  <= pe_inst.mode;
        c_shift <= pe_inst.value;
    end
end
```

Five one-bit flags, at most one of them 1: "this cycle, round", "this cycle,
add the product", and so on. (`{a, b, c} <= '0` on the left of `<=` is
concatenation used as a target: all five get 0.) These have a reset, because
a PE must do nothing until told to. The `always_comb` that follows (lines 209
to 235) is lecture 06's, with its tests replaced by the flags:

```systemverilog
if (c_rnd) begin
    acc_next = round_lanes(acc, c_mode, c_shift);
end else if (c_mac) begin
    acc_next = add_lanes(acc, prod_q, c_mode);
end else if (c_out) begin
    case (c_mode)     // clamp each acc lane into an output lane
    ...
end else if (c_pass) begin
    acc_next = prod_q;
end else if (c_clr) begin
    acc_next = '0;
    out_next = '0;
end
```

The clamp inside `c_out` is lecture 06's, unchanged. `acc` and `out` at the
bottom of the file are unchanged too.

**The RTL, part 3: the controller's taps.** `controller.sv`, lines 80 to 83:

```systemverilog
assign opd_inst      = pe_pipe[PW*0 +: PW];
assign opd_valid     = pe_vld_pipe[0];
assign pe_inst       = pe_pipe[PW*(LAT-1) +: PW];
assign pe_inst_valid = pe_vld_pipe[LAT-1];
```

`opd_inst` is stage 0. `pe_inst` is stage `LAT` − 1 = 2: two cycles later.
The PE's own flag register adds the last cycle. (`opd_valid` is section 7's
subject. Stage 3 of the row is left over from step 2: nothing reads it any
more, and a synthesis tool is free to remove flip-flops whose output nothing
uses.)

**The RTL, part 4: more product registers.** Lines 106 to 117:

```systemverilog
localparam int AW = `PE_ACCUMULATION_BITWIDTH;
logic [AW*(LAT-1)-1:0] prod_pipe;   // row k (k = 1 .. LAT-1) is bits [AW*(k-1) +: AW]

generate
    if (LAT == 2) begin : g_prod1
        always_ff @(posedge clk) prod_pipe <= prod;
    end else begin : g_prodn
        always_ff @(posedge clk) prod_pipe <= {prod_pipe[AW*(LAT-2)-1:0], prod};
    end
endgenerate

assign prod_q = prod_pipe[AW*(LAT-2) +: AW];
```

The same "row of registers" idiom as the controller's. With `LAT` = 3 it is
two 64-bit rows: row 1 takes `prod`, row 2 takes row 1, and `prod_q` is row
2. (`generate if` is lecture 05's `generate` with an `if` in place of the
`for`: it chooses which of the two versions exists, because with `LAT` = 2
there is no lower row to shift.)

As written, row 2 does nothing: the product just waits a cycle. That is on
purpose. **The second row is there for retiming to move.** The tool pulls it
back into the middle of the multiplier, so the multiply is spread over two
cycles (lecture 07, section 5: that is why the netlist has more flip-flops
than the 303 the RTL describes, and why none of them has a name you wrote).

Here is the whole PE now. Blue is what Part 3 added.

![The final PE in two rows. Top row, the multiply, left to right: matrix_input and vector_input from the memories; a blue box, zeros unless do_mul; the blue register m_q, v_q, 32 plus 32 flip-flops; a box, four multipliers, p0 32 by 32, p1 16 by 16, p2 and p3 8 by 8; the blue register prod_pipe row 1, 64 flip-flops; the blue register prod_pipe row 2, 64 flip-flops, whose output is prod_q. Below the operand register, a blue register mul8, mul16, is_pass, 3 flip-flops, fed by opd_inst and opd_valid from the controller's stage 0; its output goes up into the multipliers, labelled which lanes go to which multiplier, and opd_inst also feeds the zeros-unless box. Cycle labels: t plus 1, operands arrive and are registered at its end; t plus 2, multiply; t plus 3, wait, retiming uses it. Bottom row, the commit: a blue register holding c_rnd, c_mac, c_out, c_pass, c_clr, c_mode and c_shift, 12 flip-flops, fed by pe_inst and pe_inst_valid from the controller's stage 2, decoded in cycle t plus 3; its output goes down into a MUX, labelled what to do this cycle. prod_q enters add_lanes, one adder; a grey box round_lanes, one rounder; both feed the MUX, whose output acc_next goes to the acc register, 64 flip-flops, then the OUT clamp, then the out register, 32 flip-flops, then vector_output. acc loops back to the adder and the rounder. Cycle t plus 4: add, or round, clamp, clear; acc and out are written at its end. Each line has a slash with its width: 2 times 32 for the two operands, 64 for prod, prod_q, acc_next and acc, 32 from the clamp on, 9 plus 1 for each instruction with its valid wire, 3 and 12 for the outputs of the two decode registers.](fig/08/pe-pipeline.svg)

**Watch it run.** The same recorded example as lecture 05 (2 PEs, INT16),
now on the final RTL. This is PE 0 through tile 0. Pairs are row 0, row 1,
as in lecture 06.

| cycle | `opd_inst` | `matrix_input` · `vector_input` | `m_q` · `v_q` | `prod` | `prod_q` | `pe_inst` | flag that is 1 | `acc` |
|---|---|---|---|---|---|---|---|---|
| 7 | CLR | | 0, 0 · 0, 0 | 0, 0 | 0, 0 | | | 0, 0 |
| 8 | MAC | 1, 3 · 2, 2 | 0, 0 · 0, 0 | 0, 0 | 0, 0 | | | 0, 0 |
| 9 | MAC | 2, 0 · −1, −1 | 1, 3 · 2, 2 | 2, 6 | 0, 0 | CLR | | 0, 0 |
| 10 | MAC | −1, 2 · 3, 3 | 2, 0 · −1, −1 | −2, 0 | 0, 0 | MAC | `c_clr` | 0, 0 |
| 11 | OUT | | −1, 2 · 3, 3 | −3, 6 | 2, 6 | MAC | `c_mac` | 0, 0 |
| 12 | NOP | | 0, 0 · 0, 0 | 0, 0 | −2, 0 | MAC | `c_mac` | 2, 6 |
| 13 | CLR | | 0, 0 · 0, 0 | 0, 0 | −3, 6 | OUT | `c_mac` | 0, 6 |
| 14 | MAC | 2, −1 · 2, 2 | 0, 0 · 0, 0 | 0, 0 | 0, 0 | NOP | `c_out` | −3, 12 |
| 15 | MAC | 2, 4 · −1, −1 | 2, −1 · 2, 2 | 4, −2 | 0, 0 | CLR | | −3, 12 |

Follow the first MAC along a diagonal. Its operands 1, 3 and 2 are on the
inputs in cycle 8, in `m_q` and `v_q` in cycle 9, where the product 2, 6
appears on `prod`. The product is in `prod_q` in cycle 11. `pe_inst` says MAC
in cycle 10, so `c_mac` is 1 in cycle 11, and `acc` shows 2, 6 in cycle 12.
In lecture 05's table `acc` showed 2, 6 in cycle 9. The sums are the same
ones, three rows lower: 2, 6 then 0, 6 then −3, 12.

`out` becomes −3, 12 in cycle 15, and that is the cycle `wr_pending` is 1:
four cycles after the `WRITE` was on `buf_inst` in cycle 11, which is
1 + `LAT`.

**Counting the cycles again.** Lecture 05: the test stops counting when the
program is used up and both `buf_inst_valid` and `pe_inst_valid` are 0.
`pe_inst_valid` used to be stage 0 of the valid row. It is now stage 2, so
it falls two cycles later, and every test reports 2 more cycles:

**total cycles = 1801 × tiles + 24 + 3 × (`LAT` − 1), with tiles = 256 ÷ PEs,
rounded up.**

With 16 PEs and `LAT` = 3: 28,816 + 24 + 6 = **28,846**, which is 16,442 +
8,250 + 4,154. The recorded example takes 22 cycles where lecture 05's took
20.

**The result.** Step 3 was synthesized bottom-up (lecture 07, section 9): one
PE by itself, then the chip around sixteen frozen copies.

| | period | area (µm²) | counted power (mW) | FoM |
|---|---|---|---|---|
| step 2 | 2.2 ns | 194,162 | 32.90 | 710 |
| step 3 | 1.3 ns | 194,797 | 49.01 | **316** |

710 → 316, **55% better**, and 39% better than step 1's 517.

**Why.** The period fell from 2.2 to 1.3 ns: (1.3 / 2.2)^2.3 = 0.30. Area did
not move. Power rose by half, the usual price of a faster clock. The period
could fall because the two things that held it up are gone: the path from
the controller into the multiplier, and a whole multiply in one cycle.

> **A good place to stop.** That was the first sitting: the three steps that
> are about time. Questions 1 to 7 of "Check yourself" cover it. The second
> sitting is the two steps about power.

## 6. Step 4: operand isolation

**The problem.** Lecture 07 showed where the counted power of a PE was: of
4.48 mW of switching power in one step-3 PE, **3.93 mW was on the wires
inside the multipliers.** The 644 flip-flops' outputs carried 0.55 mW.

A multiplier has no clock. Whenever its inputs change, a wave of changes
runs through its thousands of gates, whether or not anyone wants the
product. And its inputs change every cycle: lecture 06 pointed out that the
memories always put some word on `matrix_input` and `vector_input`, even
during a CLR, an OUT or a NOP.

**The idea.** If the instruction will not use the multipliers, do not let the
operands in. Load zeros into `m_q` and `v_q` instead. A multiplier whose
inputs hold still does not switch. This is called **operand isolation**.

**The RTL.** Three lines changed in the block of section 5 and one wire was
added (final file, lines 51 to 58, without `opd_valid`, which is section 7):

```systemverilog
assign do_mul = (opd_inst.opcode == `PE_MAC_OPCODE) &&
                ((opd_inst.value == `PE_MAC_VALUE) || (opd_inst.value == `PE_PASS_VALUE));

always_ff @(posedge clk) begin
    m_q     <= do_mul ? matrix_input : '0;
    v_q     <= do_mul ? vector_input : '0;
    mul8    <= do_mul && (opd_inst.mode == `MODE_INT8);
    mul16   <= do_mul && (opd_inst.mode == `MODE_INT16);
    is_pass <= (opd_inst.opcode == `PE_PASS_OPCODE) && (opd_inst.value == `PE_PASS_VALUE);
end
```

`do_mul` is 1 when the instruction arriving with these operands is a MAC or
a PASS: the only two that use a product. `do_mul ? matrix_input : '0` is a
2-to-1 MUX with a constant 0 on one side, which is 32 AND gates. So the
hardware added is 64 AND gates and a few gates of decode per PE.

You can see it working in section 5's table. In cycles 12 and 13 the
instructions at stage 0 are a NOP and a CLR, and `m_q` and `v_q` hold 0, 0
although the memories were still driving the inputs. In lecture 06's Part 2
PE those were the cycles where a multiplier "worked out a product that
nothing uses".

**Is it still correct?** Yes, and the argument is short: the zeros replace
operands only when the instruction is not MAC or PASS, and only MAC and PASS
ever read `prod_q`. Nothing that is used has changed. The unit test and the
equivalence tests pass.

**The same idea at the other end.** Lines 202 to 205:

```systemverilog
c_mode  <= (pe_inst_valid && ((pe_inst.opcode == `PE_RND_OPCODE) ||
            ((pe_inst.opcode == `PE_MAC_OPCODE) &&
             ((pe_inst.value == `PE_MAC_VALUE) || (pe_inst.value == `PE_OUT_VALUE))))) ? pe_inst.mode : '0;
c_shift <= (pe_inst_valid && (pe_inst.opcode == `PE_RND_OPCODE)) ? pe_inst.value : '0;
```

`c_mode` is kept at 0 unless the instruction is one that looks at the mode
(RND, MAC or OUT), and `c_shift` at 0 unless it is RND. The adder, the
rounder and the clamp all have these two as inputs, and now they change less
often. This is the smaller half of the step.

**The result.**

| | period | area (µm²) | counted power (mW) | FoM |
|---|---|---|---|---|
| step 3 | 1.3 ns | 194,797 | 49.01 | 316 |
| step 4 | 1.25 ns | 201,131 | 27.66 | **168** |

316 → 168, **47% better**. One PE synthesized by itself went from 4.48 to
0.245 mW of switching power.

**Why, and what the saving really is.** The saving is real arithmetic on the
power report, and you must be able to say what it rests on. Lecture 07,
section 7: nobody gives the power report a program. It assumes every input
bit is random. Take that literally for the nine bits of `opd_inst`: `do_mul`
needs the two opcode bits to be 00 (one chance in 4) and the five value bits
to be 0 or 3 (2 chances in 32). That is 1 instruction in 64. So to the tool,
the multipliers of an isolated PE sit still 63 cycles out of 64, and almost
all of their switching power disappears.

In the real programs it is the other way round. An INT8 tile is 1 CLR, 1,024
MACs, 1 OUT and 1 WRITE: 1,024 instructions in 1,027 are MACs. On the real
workload isolation saves almost nothing, because the multipliers are almost
always needed.

So the honest statement is: **the figure of merit is defined by this report,
under this report's assumption operand isolation halves the counted power,
and on the real tests the saving would be small.** The Part 3 report says
this in plain words. The staff's own advice that clock gating "can still be
very useful" rests on the same assumption.

## 7. Step 5: the valid bit

**The problem.** A number that did not add up. One isolated PE: 0.245 mW of
switching power. Sixteen of them should be about 4 mW. The chip of step 4
reported **23.4 mW**: 1.44 mW per PE, six times the prediction.

**The cause.** Two facts you already have.

- Lecture 05, section 7: nine zero bits decode as a PE instruction. Opcode 0,
  mode 0, value 0 is **MAC INT8**.
- Lecture 07, section 7: the power report flips every input of the chip at
  random, and `rst_n` is an input. So in the tool's picture the chip is in
  reset about half the time.

Put them together. In reset, and whenever the controller is idle, the
controller's row of registers holds zeros. Stage 0 holds nine zeros, so
`opd_inst` says MAC, `do_mul` is 1, and the operand registers load whatever
the memories are driving, which the tool also treats as random. The
multipliers of all sixteen PEs keep working for a controller that is doing
nothing.

The recording shows it. This is PE 0 at step 4, in the five cycles of reset
and the two that follow:

| cycles | `rst_n` | `opd_inst` | `do_mul` | `m_q` |
|---|---|---|---|---|
| 0–4 (step 4) | 0 | 9 zeros = MAC INT8 | **1** | the memory word |
| 5, 6 (step 4) | 1 | 9 zeros | **1** | the memory word |
| 0–6 (final) | 0, then 1 | 9 zeros | **0** | 0 |

**The idea.** The controller already knows whether stage 0 holds a real
instruction: that is what `pe_vld_pipe[0]` is, and it is reset to 0. Send
that bit to the PEs and require it.

**The RTL.** Four places, a line or two each.

`controller.sv`, a new output (line 24) and its tap (line 81):

```systemverilog
output logic         opd_valid
...
assign opd_valid     = pe_vld_pipe[0];
```

`top.sv`, one wire and two connections (lines 41, 54 and 77):
`logic opd_valid;`, `.opd_valid(opd_valid)` on the controller, and the same
on every PE.

`processing_element.sv`, a new input (line 13) and one more condition (lines
50 to 52):

```systemverilog
// opd_valid matters: an idle controller sends all zeros, and all zeros is the encoding of MAC.
assign do_mul = opd_valid && (opd_inst.opcode == `PE_MAC_OPCODE) &&
                ((opd_inst.value == `PE_MAC_VALUE) || (opd_inst.value == `PE_PASS_VALUE));
```

That is the entire step: one wire from the controller to the PEs and one
`&&`.

**The result.**

| | period | area (µm²) | switching + leakage (mW) | FoM |
|---|---|---|---|---|
| step 4 | 1.25 ns | 201,131 | 23.43 + 4.24 = 27.66 | 168 |
| step 5, final | 1.24 ns | 201,734 | 2.41 + 4.30 = 6.71 | **40.2** |

168 → 40.2, **76% better**, and 94% better than the Part 2 design. Each PE's
switching power in the chip fell from 1.44 mW to about a tenth of a
milliwatt (0.10 in the first run of this step, 0.13 in the final run).
Leakage, which no RTL change touches, is now almost two thirds of the
counted power.

(The first run of this step, in a tool session shared with other jobs, gave
37.5. The fresh run of the files you submitted gave 40.2. Lecture 07,
section 10, is about that difference. 40.2 is the number to quote.)

**Why.** With the valid bit, an idle or reset controller no longer looks
like a stream of MACs. The same caveat as step 4 applies, more strongly: in
the real tests the controller is almost never idle, so this saving exists
because of how the report models the inputs. What the step fixed is a real
flaw all the same: a chip that multiplies garbage while it is held in reset
is wasting power.

**What would break without it?** Nothing that the tests check. Step 4 passes
every test without `opd_valid`. `do_mul` only chooses between real operands
and zeros for a product that is used only if `c_mac` or `c_pass` is set
later, and those come from `pe_inst_valid`. Remove `opd_valid` and the
answers stay right; the counted power goes back to 27.7 mW and the score to
168.

## 8. Now read your code

You have now read every changed line. `processing_element.sv`, final, 249
lines:

| lines | what | section |
|---|---|---|
| 3–5, 12–18 | the `LAT` parameter; the ports `opd_inst`, `opd_valid`, `pe_inst`, `pe_inst_valid` | 2, 5, 7 |
| 34–37 | `acc`, `out`, `vector_output`: unchanged from lecture 06 | |
| 46–60 | `do_mul`; the operand registers and the multiplier's three flags | 2, 5, 6, 7 |
| 74–101 | four multipliers and `prod`; PASS as "times 1" | 4 |
| 106–117 | the rows of product registers | 5 |
| 121–129 | `add_lanes`: one adder with stoppable carries | 4 |
| 133–181 | `round_lanes`: one rounder | 3 |
| 184–207 | the action flags, `c_mode` and `c_shift`, decoded a cycle early | 5, 6 |
| 209–235 | the `always_comb`: lecture 06's, driven by the flags | 5 |
| 237–245 | the `acc` and `out` registers: unchanged | |

In the other files:

| file | lines | what |
|---|---|---|
| `controller.sv` | 65–83 | the row of instruction registers and its four taps |
| `buffer.sv` | 37–57 | the row that delays a WRITE by 1 + `LAT` |
| `buffer.sv` | 73–99 | the vector side written out directly (the same job as the staff's `vector_decoder`, lecture 03, without its latches) |
| `top.sv` | 31, 40–41, 53–54, 71–77 | `LAT` = 3; the wires `opd_inst` and `opd_valid` |

The flip-flops the PE's RTL describes: 64 + 32 for `acc` and `out`, 64 for
the operands, 3 flags, 128 for the two product rows, 12 for the action
flags. That is 303, against lecture 06's 96.

## 9. Tried and not kept

Four experiments that are in the log and not in the design. An examiner may
ask "what else did you try?", and a result that says no is still a result.

**Clock gating.** Clock gating means the tool adds cells that stop the clock
to a group of flip-flops in cycles where they would only reload their old
value. One option switches it on. On the final design it gave a figure of
merit of **65** at 1.26 ns, against 37.5 for the same design without it in
the same kind of run: counted switching power went *up*, from 1.98 to 6.87
mW. We did not find out why. Say exactly that if asked; do not invent a
cause.

**Isolating the accumulator too.** Step `s7_isoacc` fed the rounder and the
clamp zeros instead of `acc` except in RND and OUT cycles, so that a MAC
changing `acc` would not make them switch. One PE by itself then missed
timing by 0.31 ns at a 1.2 ns target. The extra gates sit in the loop from
`acc` through the rounder back to `acc`, which is already one of the slow
parts. Dropped.

**A 4-stage pipeline.** `LAT` = 4 gives the multiplier one more row to be
spread over. One PE by itself still stopped near 1.15 ns, the same as with 3.
So the multiplier is no longer what limits the clock. The staff's script
says every input arrives three quarters of a period after the clock edge
(lecture 07, section 4). `opd_inst`, `matrix_input` and `vector_input` are
inputs of the PE, and between them and the first flip-flops sit the `do_mul`
decode and the AND gates. That has to fit in the last quarter of the period.
A register on the instruction right at the PE's edge would remove this limit.
It was not built, because 40.2 was already far under 100.

**64 PEs instead of 16.** Lecture 05: the only way to cut cycles is more PEs.

| | cycles | period | area (µm²) | counted power (mW) | FoM |
|---|---|---|---|---|---|
| 16 PEs | 28,846 | 1.24 ns | 200,595 | 6.29 | 37.5 |
| 64 PEs | 7,234 | 1.24 ns | 798,373 | 27.36 | **27.0** |

(Both rows are from the same kind of run, the shared session.) A quarter of
the cycles makes the time term 0.25^2.3 = 0.04 of what it was, 24 times
smaller. Area is 3.98 times larger and power 4.35 times larger, together 17
times. 24 beats 17, so 64 PEs scores better: 27.0. It was not submitted
because full credit was already reached at 16, the area is four fifths of
the 1,000,000 µm² limit, and the staff's default setup builds 16 PEs. It is in
the report as the sizing experiment.

## 10. The whole story on one page

| step | what changed | period | FoM | change | why |
|---|---|---|---|---|---|
| Part 2 | | 2.0 ns | 708 | | |
| 1 | shorter clock, same RTL | 1.5 ns | 517 | 27% better | time has the exponent 2.3; but the multiplier was never timed |
| 2 | operand and product registers; one rounder; four multipliers; one adder | 2.2 ns | 710 | 37% worse | the multiplier is timed for the first time; sharing cut area 26% and power 42% at equal clock |
| 3 | flags decoded and registered inside the PE; 3 stages; bottom-up synthesis | 1.3 ns | 316 | 55% better | no path from the controller into the arithmetic; retiming can split the multiply |
| 4 | operands are zeros unless MAC or PASS | 1.25 ns | 168 | 47% better | multipliers hold still when unused; large under the report's random inputs, small on real programs |
| 5 | the controller's valid bit joins that condition | 1.24 ns | 40.2 | 76% better | an idle or reset controller no longer decodes as MAC |

## Check yourself

Answer out loud. The rubric gives most of the credit for reasoning you can be
heard doing, even when the final answer is off.

1. Step 2 added registers, shared the rounder and shared the multipliers, and
   the figure of merit went from 517 to 710. Why did it get worse? Was the
   step a mistake?
2. Point at the lines that make "four multipliers". In INT16 mode, which
   multiplier computes lane 0, and why is taking the low 32 bits of its
   product correct?
3. In INT8 mode two lanes hold `FFFF` and `0001` in segment 0 of `x` and `y`.
   What does `add_lanes` do with the carry? What would it do in INT16 mode?
4. What does `pe_pipe <= {pe_pipe[PW*LAT-1:0], cur.pe_instruction};` build,
   with `LAT` = 3? Which bits are `pe_inst`?
5. Why did the PE get its own `mul8`, `mul16` and `is_pass` flip-flops, when
   the controller already had the instruction in a register?
6. `prod_pipe` row 2 only delays the product by a cycle. Why is it there?
   How many flip-flops does the PE's RTL describe, and why does the netlist
   have more?
7. A MAC's `READ` is on `buf_inst` in cycle 7. In which cycle does `acc`
   show its sum, in Part 2 and in the final design? Then why do the tests
   report only 2 more cycles?
8. What is `do_mul`, and what hardware does `m_q <= do_mul ? matrix_input :
   '0` add? Why is the answer still correct?
9. Is your power saving real?
10. What would break if you removed `opd_valid` from line 51?
11. Why not 64 PEs, if it scores 27?
12. You tried clock gating. What happened, and why?

## Answers

1. The period went from 1.5 to 2.2 ns, and time carries the exponent:
   (2.2 / 1.5)^2.3 = 2.4. Counted power nearly halved (59.82 → 32.90 mW) and
   area rose 3%, and 2.4 × 0.55 × 1.03 is about 1.37. It was not a mistake.
   In the Part 2 RTL the multiplier's inputs came straight from the memories,
   which are empty boxes in synthesis, so that path was never checked; 517
   was measured with the longest path untimed. Step 2 put registers on both
   sides of the multiplier, so it is timed, and 2.2 ns is what a whole
   multiply in one cycle honestly needs. The sharing inside the step worked:
   at an equal 1.5 ns target it was 26% smaller and used 42% less power.
   Step 3 then got the period back down.
2. Lines 95 to 98, the four `*`: `p0` (32 × 32), `p1` (16 × 16), `p2` and
   `p3` (8 × 8). In INT16, lane 0 goes to `p0`: line 86 makes `a0` the low 16
   bits of the vector operand, sign-extended to 32, and line 87 does the same
   for the matrix operand. Sign extension does not change the numbers, so
   `p0` is their true product written in 64 bits. A product of two 16-bit
   numbers fits in 32 bits, so the 64-bit result is that product
   sign-extended and its low 32 bits are the product. Line 101 takes
   `p0[31:0]`.
3. `FFFF` + `0001` = `0000` with a carry out of segment 0. In INT8,
   `cross_inner` is 0, so the extra bit above segment 0 is 0 in both
   operands: the carry lands there, makes that extra sum bit 1, and stops.
   The extra bit is thrown away, so the lane is `0000` and its neighbour is
   untouched: −1 + 1 = 0 in a 16-bit lane. In INT16, `cross_inner` is 1, so
   the extra position adds 1 + 0 + the carry = binary 10: it becomes 0 and
   the carry goes on into segment 1, as it should inside one 32-bit lane.
4. A row of four 9-bit registers, 36 flip-flops, in which each stage takes
   the stage below it at every clock edge and stage 0 takes the current PE
   instruction. An instruction climbs one stage per cycle. `pe_inst` is stage
   `LAT` − 1 = 2: bits 26 to 18.
5. Because of where the register was. Step 2's worst path started at the
   instruction register in the controller, crossed into the PE, was decoded,
   chose the operands and ran through the whole multiplier. Retiming could
   have fixed it by moving a register, but it does not move registers across
   a module boundary. With the flags registered inside the PE, the long path
   starts at a local flip-flop, only a short decode crosses the boundary, and
   retiming is free to rebalance the rest.
6. For retiming. As written it is a spare row after the multiplier; the tool
   moves it back into the middle of the multiplier so the multiply takes two
   cycles of the clock instead of one. The RTL describes 303 flip-flops (96
   for `acc` and `out`, 64 operands, 3 flags, 128 product, 12 action flags).
   The netlist has more because the middle of a multiplier has more wires
   than its output, so a row moved there needs more flip-flops (lecture 07,
   section 5).
7. Part 2: operands and `pe_inst` in cycle 8, `acc` shows the sum in cycle 9.
   Final: operands in cycle 8, `m_q` and `v_q` in cycle 9, the product in
   `prod_q` in cycle 11, `c_mac` in cycle 11, `acc` shows the sum in cycle
   12. Three cycles later. The tests do not count to the last sum. They stop
   when `buf_inst_valid` and `pe_inst_valid` are both 0, and `pe_inst_valid`
   is now stage 2 of the valid row where it used to be stage 0, so it falls
   2 cycles later. The last WRITE still lands before that: 1 + `LAT` cycles
   after the `WRITE`, one cycle before `pe_inst_valid` falls.
8. `do_mul` is 1 when the instruction that arrives with the operands is a
   valid MAC or PASS. The line is a 2-to-1 MUX with a constant 0, which is 32
   AND gates in front of the 32 flip-flops of `m_q` (and the same for `v_q`).
   It is correct because zeros are loaded only for instructions that never
   read the product: only MAC and PASS use `prod_q`.
9. In the report, yes: counted power went from 49.0 to 6.7 mW and those are
   the staff's own report commands on the whole chip. On the real programs,
   mostly no, and I say so in the report. The power report is given no
   program; it assumes inputs and memory outputs are random, so a MAC looks
   rare (1 instruction in 64 for random bits) and the controller looks idle
   or in reset about half the time. In the real tests 1,024 of every 1,027
   instructions are MACs and the controller is never idle, so the
   multipliers would be busy nearly all the time. The figure of merit is
   defined by this report, so the changes count; what they would save on
   real workloads is the idle and reset time, which is small.
10. Nothing the tests check. The design passed every test before `opd_valid`
    existed. `do_mul` only decides whether the operand registers load real
    words or zeros; whether a product is used is decided later by `c_mac`
    and `c_pass`, which come from `pe_inst_valid`. What changes is power in
    the report: a controller in reset or idle sends nine zeros, nine zeros
    decode as MAC INT8, so the multipliers would run on whatever the
    memories drive. Each PE's switching power goes back from about 0.1 to
    1.44 mW and the score from 40.2 to 168.
11. It does score better: cycles fall from 28,846 to 7,234, the time term
    shrinks 24 times, and area and power grow about 17 times between them,
    so 37.5 becomes 27.0. It was not needed: full credit is at 100 and the
    16-PE design is at 40. It costs four times the area (798,373 µm² of the
    1,000,000 allowed), takes more than twice as long to synthesize, does not
    match the staff's default of 16 PEs, and I did not repeat it as a fresh
    standalone run. It is in the report as the sizing experiment.
12. I turned on the tool's automatic clock gating for the final design. The
    figure of merit was 65 at 1.26 ns against 37.5 without it: counted
    switching power rose from 1.98 to 6.87 mW. I do not know why. My guess
    would have been that it helps, since gated flip-flops switch less, so
    this is a result I measured and could not explain, and I left it out of
    the design.
