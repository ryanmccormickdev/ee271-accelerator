# Lecture 07 · What synthesis made of it

> **Level:** the tool and its reports. No new RTL.
> **You arrive with:** registers and logic between them (lecture 02) · the four boxes and `g_pe[i].u_pe` (lecture 05) · where a PE's delay, area and power come from (lecture 06, section 12)
> **You leave with:** cell, library, netlist · clock-to-Q, setup time, slack · every line of the timing report · input delay · retiming · the area report · internal, switching and leakage power · the figure of merit worked by hand · what each line of the synthesis script promises · the two-stage (bottom-up) flow

## The problem

Lectures 01 to 06 read RTL: text that says which registers exist and what
logic sits between them. A chip is not made of text. It is made of small
ready-made circuits, a NAND here, a flip-flop there, and somebody has to pick
them and wire them. That somebody is a program called Design Compiler, and the
step is called **synthesis**.

The tool leaves behind a folder of reports. In the oral exam those reports are
on your screen, and the questions are of this kind: where does 40.2 come from,
what is this line, why is the slack positive, which of these three powers
counts. This lecture reads every report of your final run, in an order that
builds, so that you can answer by pointing.

All the files are in one folder. (Report excerpts in this lecture have some
spaces between columns removed so that they fit the page. The numbers are
unchanged.)

```
caddy-runs/final-p16-t1.24/
    results.txt                  six lines: the whole result
    reports/timing_report_maxsm  the slowest path
    reports/area_report          area, and area_report_hier: box by box
    reports/power_report         power, and power_report_hier: box by box
    reports/qor_report           a one-page summary
    reports/pe_alone_timing      the same for one PE by itself (section 9)
    compile.log                  everything the tool printed
    dc_synth.tcl                 the script the tool ran
```

The name says what the run was: the **final** design, **16** PEs, a clock
period of **1.24** ns.

One warning before starting. These reports are of the final Part 3 design, not
of the Part 2 RTL that lectures 03 to 06 read. Lecture 08 goes through every
change. To read the reports you only need three facts about it:

- **The PE has more registers.** The operands are stored in registers when
  they arrive, the product is stored before it is added, and only then is
  `acc` updated. A MAC is spread over three clock cycles.
- **There are four multipliers per PE, not seven.** They are shared between
  the modes.
- **Each test takes two more cycles:** 16,442, 8,250 and 4,154 where lecture
  05 counted 16,440, 8,248 and 4,152.

## 1. From RTL to cells

A **cell** is one small circuit that somebody designed, measured and drew
once: an inverter, a 2-input NAND, a flip-flop. A **library** is the catalogue
of cells you are allowed to use. Yours is called `NangateOpenCellLibrary`, and
its name is at the top of every report. For each cell the catalogue lists
three things that matter here:

- **its area**, in µm²
- **its delay**: how long after an input changes the output has changed
- **its leakage**: the small power it uses just by being switched on, even
  when nothing changes

Synthesis reads the RTL and replaces every piece of logic with cells from the
catalogue that compute the same thing. `a && b` becomes an AND cell or a NAND
and an inverter. A `*` becomes thousands of cells. Each bit of each register
becomes one flip-flop cell. The result is a **netlist**: a list of cells and
of the wires (**nets**) between them.

Cell names look like `NAND2_X1`, `AOI21_X1`, `DFFR_X1`. The first part is the
function (`NAND2` is a 2-input NAND, `DFFR` is a D flip-flop with a reset
input, `AOI21` is a small AND-OR-invert combination). `X1` is the size: an
`X2` is the same function built with bigger transistors, so it drives a heavy
load faster and costs more area and leakage.

Your final chip, from `reports/qor_report`:

| what | how many |
|---|---|
| cells in total (`Leaf Cell Count`) | 120,322 |
| of those, flip-flops (`Sequential Cell Count`) | 10,669 |
| of those, gates (`Combinational Cell Count`) | 109,653 |

The tool is free to choose. The same RTL can become a small slow netlist or a
large fast one. What it aims for is set by the clock period you give it, so
timing comes first.

(`docs/chip-explorer.html` draws a netlist of this same RTL gate by gate. It
was built from an earlier run, the 37.5 one of section 10, so its cell names
and its slowest path are not the ones quoted below.)

## 2. One path, one clock period

Lecture 02's picture of the chip is: registers, and logic between them. On
every rising clock edge each flip-flop copies D to Q. The new Q values then
ripple through the logic and arrive at the D inputs of the next flip-flops,
which copy them on the next edge.

That only works if the ripple is finished in time. Follow one bit:

1. The clock rises. The first flip-flop's Q does not change instantly. The
   wait is its **clock-to-Q delay**.
2. The change goes through the cells between the two flip-flops, one after
   another. Each adds its delay.
3. The value must be steady at the second flip-flop's D a little *before* the
   next rising edge. That margin is the flip-flop's **setup time**. A value
   that changes inside it may be copied wrong.

A route from one flip-flop, through logic, to the next flip-flop is called a
**path**. For every path the tool works out two times:

- **data arrival time:** when the value really gets to D
- **data required time:** the latest it is allowed to get there, which is the
  clock period minus the setup time

and subtracts:

**slack = data required time − data arrival time**

Positive slack: the value is early, with that much to spare. Negative slack:
the value is late, and at that clock period the chip would copy garbage on
that path. A chip has millions of paths and one clock, so the only path that
matters is the one with the least slack, the **critical path**. If its slack
is zero or more, every path is fine. That is what "timing is met" means.

Here is your critical path, drawn to scale:

![Top: a launch flip-flop named clk_r_REG116_S6, an arrow into a box of 25 cells of logic, an arrow into a capture flip-flop named clk_r_REG49_S5, both on the same clock. Below: a bar for one clock period of 1.24 ns. It is split into clock to Q 0.0856, through the logic 1.0827, slack 0.0301 and setup time 0.0416. An enlarged copy of the last 0.1 ns marks data arrives at 1.1683, data must be there at 1.1984, and the next edge at 1.24.](fig/07/path.svg)

Of the 1.24 ns, 1.0827 go to the logic. The spare 0.0301 ns is about a
fortieth of the period. The handout's rule is that you may only use a clock
period in your figure of merit if the design synthesizes at it "without any
timing violations", so a result with negative slack does not count at all.

## 3. Reading the timing report

Now the same path as the tool prints it. Open
`reports/timing_report_maxsm`. First the header:

```
Operating Conditions: typical   Library: NangateOpenCellLibrary
Wire Load Model Mode: top

  Startpoint: g_pe[0].u_pe/DP_OP_1032_125_9252/clk_r_REG116_S6
              (rising edge-triggered flip-flop clocked by clk)
  Endpoint: g_pe[0].u_pe/DP_OP_1032_125_9252/clk_r_REG49_S5
            (rising edge-triggered flip-flop clocked by clk)
  Path Type: max
```

- **Startpoint** and **Endpoint** are the two flip-flops. Both names begin
  with `g_pe[0].u_pe`, lecture 05's name for PE 0. So the slowest path of the
  whole chip is inside a PE, not in the controller or the buffer.
- `DP_OP_...` is a name the tool gave to a block of arithmetic it built. The
  flip-flops' own names are explained in section 5.
- **Path Type: max** means this is the check for values that arrive too late.

Then the path, cell by cell. Most of the middle is cut here:

```
  Point                                                   Incr       Path
  --------------------------------------------------------------------------
  clock clk (rise edge)                                 0.0000     0.0000
  clock network delay (ideal)                           0.0000     0.0000
  .../clk_r_REG116_S6/CK (DFFS_X1)                      0.0000 #   0.0000 r
  .../clk_r_REG116_S6/Q (DFFS_X1)                       0.0856     0.0856 f
  g_pe[0].u_pe/U3633/ZN (AOI21_X1)                      0.0538     0.1394 r
  g_pe[0].u_pe/U3634/ZN (OAI21_X1)                      0.0371     0.1765 f
        ... 21 more cells ...
  g_pe[0].u_pe/U2431/ZN (OAI21_X1)                      0.0354     1.0945 f
  g_pe[0].u_pe/U2430/Z (MUX2_X1)                        0.0669     1.1614 f
  .../clk_r_REG49_S5/D (DFFR_X1)                        0.0069     1.1683 f
  data arrival time                                                1.1683
```

Read it one line at a time:

- **Each line is one pin of one cell.** `U3633/ZN (AOI21_X1)` is the output
  pin `ZN` of a cell named `U3633`, which is an `AOI21_X1`.
- **`Incr`** is the delay this step adds. **`Path`** is the running total
  since the clock edge. 0.0856 + 0.0538 = 0.1394.
- **`r` and `f`** say whether the output rises or falls at that moment.
- **The clock edge is at time 0.** `clock network delay (ideal)` is 0.0000:
  the tool pretends the clock reaches every flip-flop at the same instant. No
  clock wiring has been built yet, so there is nothing to measure.
- **The first real number, 0.0856, is the clock-to-Q delay** of the launch
  flip-flop: from its clock pin `CK` to its output `Q`.
- **Then 25 cells**, each adding 0.03 to 0.07 ns. Count the `U` lines in the
  file: 25, the same number the summary report gives as `Levels of Logic`.
  From 0.0856 to 1.1614 is 1.0758 ns, about 0.043 ns per cell.
- **The last 0.0069** is the wire into the capture flip-flop's `D` pin.

So the value arrives 1.1683 ns after the clock edge. The second half of the
report works out when it had to:

```
  clock clk (rise edge)                                 1.2400     1.2400
  clock network delay (ideal)                           0.0000     1.2400
  .../clk_r_REG49_S5/CK (DFFR_X1)                       0.0000     1.2400 r
  library setup time                                   -0.0416     1.1984
  data required time                                               1.1984
  --------------------------------------------------------------------------
  data required time                                               1.1984
  data arrival time                                               -1.1683
  --------------------------------------------------------------------------
  slack (MET)                                                      0.0301
```

The next clock edge is at 1.24, the period. The flip-flop's setup time, from
the library, is 0.0416. So the value has to be there by 1.24 − 0.0416 =
1.1984. It is there at 1.1683. 1.1984 − 1.1683 = 0.0301, and the tool writes
`MET`.

Three more things to know about this report:

- **It shows one path, the worst.** `reports/timing_top20` lists the twenty
  worst. The first sixteen are this same path in PE 0, PE 1, up to PE 15, all
  with slack 0.0301. The sixteen PEs are identical copies, so they have
  identical paths.
- **What is this path in the RTL?** The report cannot say directly: the
  flip-flops no longer have their RTL names (section 5). What it does show is
  a run of alternating `AOI21` and `OAI21` cells, which is the usual shape of
  a carry running through an adder, ending in a `MUX2` in front of a
  flip-flop that has a reset input.
- **Where the wire delays are.** There is no layout, so no wire has a length.
  The tool estimates each wire from how many inputs it feeds, using a table
  called the **wire-load model** (`1K_hvratio_1_4` in the header). The
  estimate is already inside each `Incr`.

`reports/qor_report` repeats the result in a few lines, and it is the quickest
place to check that nothing is violated:

```
  Levels of Logic:              25.00
  Critical Path Length:          1.17
  Critical Path Slack:           0.03
  Critical Path Clk Period:      1.24
  Total Negative Slack:          0.00
  No. of Violating Paths:        0.00
```

> **✏️ Sketch 1 ★: the bar.** Without looking, draw the 1.24 ns bar and its
> four pieces, and write the three times 1.1683, 1.1984 and 1.24 under it.
> Then say out loud what each piece is and which line of the report it comes
> from.

## 4. Paths that begin outside: input delay, and the empty boxes

Not every path starts at a flip-flop. Some start at an input of the design.
The tool cannot know when an input changes, so the script tells it:

```tcl
set_input_delay -clock $CLK [ expr $CLK_PERIOD*3/4 ] $all_inputs_wo_rst_clk
```

In words: assume every input changes three quarters of a period after the
clock edge. That is a deliberately harsh promise. It leaves only a quarter of
the period for any logic between an input and the first flip-flop behind it.

`top` has almost no inputs (`clk`, `rst_n` and `instruction_count`), so in the
chip's own report this rule hardly shows. It shows in the report for one PE by
itself, `reports/pe_alone_timing`, where every PE port is an input. Section 9
explains why that report exists. One of its paths:

```
  clock clk (rise edge)                  0.0000     0.0000
  input external delay                   0.9075     0.9075 f
  opd_inst[opcode][1] (in)               0.0025     0.9100 f
  U1935/ZN (INV_X1)                      0.0189     0.9289 r
  U1653/ZN (AND3_X1)                     0.0524     0.9813 r
  U1635/ZN (AND4_X1)                     0.0713     1.0526 r
  U2046/ZN (OAI211_X1)                   0.0491     1.1017 f
  U8110/ZN (NOR3_X1)                     0.0628     1.1644 r
  clk_r_REG536_S1/D (DFF_X1)             0.0073     1.1717 r
```

The PE was synthesized at 1.21 ns, and 0.75 × 1.21 = 0.9075. The path starts
with 0.9075 ns already spent before the instruction bit even arrives. Five
cells of decoding later it is at 1.1717. For this path five cells are all
the logic the period has room for.

**The empty boxes.** The three data memories and the instruction memory are
not synthesized. The synthesis file list has the staff's `macros/array.sv`,
a module with ports and nothing between `);` and `endmodule`. That is why the
area report says
`Macro/Black Box area: 0.000000`, and why the memories add nothing to the area
or to the leakage: this is where lecture 03's "the Part 3 numbers don't count
the memories" is set up.

An empty box has a second effect, and it is the hidden problem of the Part 2
design. A path needs a starting time: a clock edge at a flip-flop, or an input
delay at an input. The output of an empty box is neither. **A path that starts
at a memory output has no starting time, so the tool does not check it.**

In the Part 2 RTL of lecture 06, `matrix_input` and `vector_input` came
straight from the memories into the multipliers and on into `acc`. So the
longest path in that design, a memory word through a 32 × 32 multiplier and a
64-bit adder, was never checked. Its report said timing was met at 1.5 ns
(`caddy-runs/s1_base-p16-t1.5`, slack 0.0000). That was true only of the
paths the tool looked at. Lecture 08 starts from this.

The same empty boxes explain one line of the script:

```tcl
set_dont_touch [get_cells u_buffer/u_output_mem]
```

`top` has no outputs. The only place a result ever goes is the output memory,
and that is an empty box, so nothing reads what is written into it. A tool
that finds logic whose result nobody reads deletes it. Without this line it
deletes the output memory and then everything that only feeds it. The line
says: leave that box alone.

## 5. Why the flip-flops have strange names: retiming

The final PE's RTL describes 303 flip-flops (the operand registers, the
product registers, a few decoded instruction bits, `acc` and `out`). The
netlist of one PE has 656. And in the timing reports none of them is called
`acc` or `m_q`: every flip-flop that appears there is called `clk_r_REG` and a
number.

The cause is **retiming**, which the script switches on with the `-retime`
option. A register and the logic next to it can be swapped without changing
what the circuit computes: take the flip-flops at the output of a block of
logic and put flip-flops at its inputs instead, or the other way round. The
tool does this to even out the stages. The RTL puts two rows of product
registers after the multiplier, where they do nothing useful. Retiming pulls
them back into the middle of the multiplier, so that one long multiply
becomes shorter pieces with registers between them. In the middle of a
multiplier there are more wires than at its output, so there are more
flip-flops after the move than before. A moved flip-flop no longer holds any
signal that has a name in the RTL, so the tool invents one.

Two limits to know:

- **Retiming cannot move a register across a module boundary.** A register in
  the controller stays in the controller.
- **It cannot move a register out of a loop freely.** The log says so about
  `acc`, whose output feeds back into its own input: `Pipeline detection
  aborted. Reason: cell acc_reg[63] is on a feedback loop.`

## 6. The area report

`reports/area_report` is short. The lines that matter:

```
Number of cells:                       120340
Number of combinational cells:         109649
Number of sequential cells:             10673

Combinational area:             149570.470022
Noncombinational area:           52163.663803
Macro/Black Box area:                0.000000
Net Interconnect area:      undefined  (Wire load has zero net area)

Total cell area:                201734.133825
```

- **Total cell area** is the Area in your figure of merit: **201,734 µm²**. It
  is the sum of the catalogue areas of all the cells.
- **Combinational** means gates. **Noncombinational** (also called sequential)
  means flip-flops. Three quarters of the area is gates.
- **Net Interconnect area: undefined.** Wires are not counted at all. With no
  layout there is nothing to count.
- The cell counts differ slightly from `qor_report` (10,673 flip-flops here,
  10,669 there). These files do not say why. The area is identical in both,
  and the area is what you report.

`reports/area_report_hier` splits the total by box:

```
Hierarchical cell      Absolute     Percent  Combi-       Noncombi-
                       Total        Total    national     national
top                    201734.1338    100.0     435.9740    925.6800
g_pe[0].u_pe            12523.2800      6.2    9320.9060   3202.3740
g_pe[10].u_pe           12523.2800      6.2    9320.9060   3202.3740
      ... 14 more identical rows ...
```

Every PE is 12,523.28 µm², the same to the last digit, because they are the
same netlist sixteen times. The `top` row's last two columns are what is
*directly* in `top` and not inside a PE: 435.97 + 925.68 = 1,361.65 µm². The
controller, the buffer and the instruction memory's logic do not have rows of
their own, because the tool dissolved those three modules into `top` (the log:
`Ungrouping hierarchy u_controller`).

![Top bar: the chip's 201,734 µm² as sixteen equal blocks numbered 0 to 15, the PEs, 12,523 µm² each and 200,372 µm² together, 99.3%, and a thin sliver at the end, the controller, buffer and instruction memory logic, 1,362 µm², 0.7%. Bottom bar: one PE's 12,523 µm² split into combinational cells, 6,829 cells and 9,321 µm², 74%, and flip-flops, 656 of them and 3,202 µm², 26%.](fig/07/area.svg)

This is lecture 06's "the chip pays for the PE sixteen times" as a
measurement. **99.3% of the area is PEs.** Everything lectures 03 and 04
described is the sliver at the right. Any change that is not inside the PE
cannot move the area.

## 7. The power report

`reports/power_report` splits power three ways. These are the three you must
be able to tell apart:

- **Leakage power.** Every cell leaks a little current all the time it is
  switched on, whether or not anything changes. It depends on how many cells
  there are and how big they are, and on nothing else.
- **Switching power.** Every time a net changes between 0 and 1, the wire and
  the inputs hanging on it have to be charged or discharged. This is the
  power spent *on the nets between cells*. It depends on how often nets
  change.
- **Internal power.** The power spent *inside* a cell when it switches. The
  biggest part is in the flip-flops: the clock pin of every flip-flop changes
  twice in every cycle whether or not its data changes.

Switching and internal together are called **dynamic** power: they exist only
because things change.

```
  Cell Internal Power  =  59.8295 mW   (96%)
  Net Switching Power  =   2.4086 mW    (4%)
Total Dynamic Power    =  62.2381 mW  (100%)

Cell Leakage Power     =   4.3032 mW

                 Internal       Switching       Leakage         Total
Power Group      Power          Power           Power           Power
black_box          0.0000         55.2377         0.0000         55.2377
clock_network     54.5086        149.2554     5.7317e+03        209.4957
register       5.8732e+04        440.9983     8.6426e+05      6.0037e+04
combinational  1.0435e+03      1.7630e+03     3.4332e+06      6.2398e+03
Total          5.9830e+04 uW   2.4085e+03 uW  4.3032e+06 nW   6.6541e+04 uW
```

**Mind the units in the `Total` row:** internal and switching are in µW,
leakage is in nW. 4.3032e+06 nW is 4.3032 mW.

**Which ones count.** The staff ruled on Ed (post 351) that the Power in the
figure of merit is **switching plus leakage**, and that internal power is left
out. So from the `Total` row:

2.4085 mW + 4.3032 mW = **6.71 mW**

![Three bars to the same scale. Internal: 59.83 mW, grey, not counted in the figure of merit. Switching: 2.41 mW, counted. Leakage: 4.30 mW, counted. Below: switching plus leakage is 6.71 mW, the Power in the figure of merit.](fig/07/power.svg)

The 59.83 mW that is nine tenths of the chip's power does not enter your
score. Of what does count, leakage is 64% and switching is 36%.

**Where the counted power is.** The rows of the table give the groups: of the
2.41 mW of switching, 1.76 mW is on nets driven by gates (`combinational`),
0.44 mW on the outputs of flip-flops (`register`), 0.15 mW on the clock, and
0.06 mW on the nets that come out of the memories (`black_box`). The memories
have no internal power and no leakage, being empty, but the wires they drive
still count.

`reports/power_report_hier` gives it by box. Each PE has between 129.9 and
131.5 µW of switching power and 267 µW of leakage. Sixteen of them make 2.09
of the 2.41 mW of switching and 4.28 of the 4.30 mW of leakage.

**How does the tool know how often a net changes?** It does not. Nobody gave
it a simulation of your tests. The top of the report says so:

```
Information: Propagating switching activity
             (high effort zero delay simulation). (PWR-6)
Warning: Design has unannotated primary inputs. (PWR-414)
Warning: Design has unannotated sequential cell outputs. (PWR-415)
Warning: Design has unannotated black box outputs. (PWR-428)
```

"Unannotated" means: nobody told me how this signal behaves. For such a
signal the tool uses a default. It assumes the signal is 1 half of the time
and changes once in every ten clock cycles, at random. Then it works out,
cell by cell, what that implies for every net further in. You can see both
numbers in the net-by-net lists, `reports/power_nets` and
`reports/pe_alone_power_nets`, whose columns are:

```
                             Total      Static   Toggle   Switching
Net                          Net Load   Prob.    Rate     Power
n8166                         28.049    0.500    0.0826      1.4024
```

**Static probability** is the fraction of time the net is 1. **Toggle rate**
is changes per nanosecond. This line is from the PE-alone list, where the
clock is 1.21 ns: 0.0826 × 1.21 = 0.1, one change in ten cycles. Forty-three
of the 300 nets in that list have exactly these two default values.

So the power in your figure of merit is **the power of a chip whose inputs
and memory outputs are random noise**, not the power of the chip running the
three tests. Two lines from the chip's own list show how different that is:

```
opd_valid                     44.996    0.424    0.0725      1.9744
pe_inst[value][0]            122.410    0.188    0.0319      2.3603
```

The tool believes `opd_valid`, the controller's "a real instruction is being
issued" bit, is 1 for 42% of the time. In the real tests it is 1 in almost
every cycle. Keep this fact. Lecture 08's two biggest gains only make sense
with it.

## 8. The figure of merit by hand

`results.txt` is six lines that the script copies out of the reports:

```
1.24
0
  slack (MET)                                                0.0301
Total Dynamic Power    =  62.2381 mW  (100%)
                 Internal       Switching       Leakage         Total
Total          5.9830e+04 uW   2.4085e+03 uW  4.3032e+06 nW   6.6541e+04 uW
Cell Leakage Power     =   4.3032 mW
Total cell area:                201734.133825
```

The clock period, an error flag (0 means no error), the worst slack, the power
table's `Total` row, and the area. Everything for the figure of merit is here
except the cycle counts, which come from the three equivalence tests.

FoM = (T<sub>int8</sub> + T<sub>int16</sub> + T<sub>int32</sub>)<sup>2.3</sup> × Area (µm²) × Power (mW) × 10<sup>−15</sup>

Each T is a test's cycle count times the clock period, in ns.

| step | working | result |
|---|---|---|
| cycles | 16,442 + 8,250 + 4,154 | 28,846 |
| time | 28,846 × 1.24 ns | 35,769 ns |
| time to the power 2.3 | 35,769<sup>2.3</sup> | 2.972 × 10<sup>10</sup> |
| × area | × 201,734 | 5.996 × 10<sup>15</sup> |
| × power | × 6.71 | 4.024 × 10<sup>16</sup> |
| × 10<sup>−15</sup> | | **40.2** |

Lower is better. Full credit is 100 or less (Ed post 332).

**What the exponent 2.3 does.** Area and power enter once each. Time enters
to the power 2.3. So the same percentage is worth more than twice as much on
time:

| change | effect on the figure of merit |
|---|---|
| area 10% smaller | 10% better |
| power 10% smaller | 10% better |
| time 10% shorter | 0.9<sup>2.3</sup> = 0.785, so 21.5% better |
| time halved | 0.5<sup>2.3</sup> = 0.203, so 80% better |

Time is cycles × period, so there are two ways to shorten it: fewer cycles,
or a shorter clock period. Neither is free:

- **A shorter period costs power and area.** Everything toggles more often,
  and the tool picks bigger, faster cells to keep up. Your own first
  experiment shows it. The Part 2 design at 2.0 ns scored 708. The same RTL
  at 1.5 ns has a time term 48% smaller (0.75<sup>2.3</sup> = 0.52), but its
  switching power went from 39.7 to 55.3 mW and its area rose 3%, so it
  scored 511: 28% better, not 48%.
- **Fewer cycles means more PEs.** Lecture 05 ended on this question. With 64
  PEs the three tests take 7,234 cycles instead of 28,846, a quarter. A
  quarter to the power 2.3 is 0.042, twenty-four times better. But there are
  four times the PEs: the area was 3.98 times larger and the counted power
  4.35 times. 0.042 × 3.98 × 4.35 = 0.72. A run of the final RTL with 64 PEs
  scored 27.0, against 37.5 for the same kind of run with 16. More PEs wins,
  but by 28%, not by 24 times. Lecture 08 says why you still submit 16.

## 9. The script: what the tool was told

The tool did not choose the clock, the wire estimates or the harsh inputs.
`dc_synth.tcl` told it. The lines before "Synthesize Design" are the staff's,
and they are a list of promises about the world outside the design. The staff
said on Ed (post 338) not to change the I/O delays, the wire-load model or
the operating conditions, and you did not.

| line | what it promises |
|---|---|
| `create_clock $CLK -period $CLK_PERIOD` | The clock repeats every 1.24 ns. Every slack is measured against this. |
| `set_wire_load_model -name 1K_hvratio_1_4` | Estimate each wire's load from how many inputs it feeds, with this table. |
| `set_input_delay ... $CLK_PERIOD*3/4 ...` | Inputs change three quarters of a period after the clock edge (section 4). |
| `set_max_fanout 4.0 [... inputs]` | An input may drive at most 4 units of load directly. More, and the tool must add buffers. |
| `set_driving_cell -lib_cell "INV_X1" ...` | Each input is driven by a small inverter outside, so it is not infinitely strong. |
| `set_dont_touch [get_cells u_buffer/u_output_mem]` | Leave the output memory in place (section 4). This line is yours. |

The command that does the work is `compile_ultra`. In the staff's script it
is called once, on the whole chip. That is a **flat** compile: the tool sees
`top` with sixteen separate PEs in it and optimizes everything at once.

Your script calls it twice. This is the one place where your flow differs
from the staff's, and the staff allow it if the report explains it (Ed post
309).

![Left box, stage 1: one PE by itself, 7,485 cells, clock 1.21 ns which is 1.24 minus 0.03, inputs arrive three quarters of a period late, worst slack plus 0.0001 ns. An arrow labelled frozen, set_dont_touch, leads to the right box, stage 2: top around 16 frozen copies of the PE, the controller and buffer synthesized here, clock 1.24 ns, worst slack plus 0.0301 ns. From stage 2 an arrow goes down to the staff's reports, written for the whole of top: timing, area, power, into results.txt. A note under stage 1: the same PE path has 0.03 ns more room inside the chip, 0.0001 plus 0.03 is 0.0301.](fig/07/bottomup.svg)

**Stage 1: one PE by itself.** The script points the tool at the PE alone and
gives it the same promises as above, applied to the PE's own ports, with a
clock 0.03 ns shorter than the target: 1.21 ns. `compile_ultra -retime` then
builds the PE as fast as that asks. The PE's reports are saved as
`pe_alone_timing`, `pe_alone_area` and `pe_alone_power`. Its worst path:

```
  data arrival time                                                1.1683
  clock clk (rise edge)                                 1.2100     1.2100
  library setup time                                   -0.0416     1.1684
  slack (MET)                                                      0.0001
```

**Stage 2: the chip around it.** The script goes back to `top`, marks the
finished PE `set_dont_touch` so that it cannot be changed again, and runs
`compile_ultra` on what is left: the controller and the buffer. All sixteen
PEs are now the same frozen netlist. Then the staff's report commands run on
the whole of `top`, exactly as in their script.

Compare the two worst paths. It is the same path with the same arrival time,
1.1683. Alone, against a 1.21 ns clock, it has 0.0001 ns to spare. In the
chip, against 1.24 ns, it has 0.0301. The 0.03 ns difference is the guard the
script left on purpose, so that small differences between "alone" and "in the
chip" cannot turn into a violation.

**Why bother?** An earlier experiment on the Part 3 PE (before the last two
changes) showed it. The PE by itself reached about 1.15 ns. The same PE
inside a flat compile of the chip reached only about 1.6 ns: at a 1.0 ns
target it missed by 0.66 ns. In the flat run the slow paths were inside the
PEs, through a whole multiplier. With sixteen separate copies to retime at
once, the tool had spread the pipeline registers badly. Its own estimate of
what retiming could reach was 2.14 ns for the chip and 1.39 ns for one PE.
One small problem solved well and copied sixteen times beat one big problem
solved badly. It is also faster: this whole run took 0.39 hours.

**What freezing costs.** The tool can no longer improve anything that crosses
the edge of a PE. It cannot, for example, move a register from the controller
into a PE or shrink a gate inside a PE because of what is outside it. That is
why the final PE decodes its own copy of the instruction, inside (lecture
08): little logic is left sitting on that edge.

**Is the result still honest?** Every number in `results.txt` comes from the
staff's report commands run on the whole chip. Stage 1 only decides how the PE
is built. And the PE's input paths, which the chip-level report cannot check
because they start at the empty-box memories (section 4), *are* checked in
stage 1, under the three-quarter rule.

## 10. The same files twice

One more thing you should be able to say without being asked, because the
numbers show it.

| run | where | PE alone | chip slack | FoM |
|---|---|---|---|---|
| 1.24 ns, in a tool session shared by several jobs | `caddy-runs/s8_valid-p16-t1.24-l3-bu` | −0.0101, 7,588 cells | +0.0099 | 37.5 |
| 1.24 ns, a fresh `make synthesize` | `caddy-runs/final-p16-t1.24` | +0.0001, 7,485 cells | +0.0301 | **40.2** |
| 1.26 ns, a fresh `make synthesize` | `caddy-runs/final-p16-t1.26` | −0.0483 | **−0.0183** | does not count |

The first two rows are the same RTL, the same script and the same period. The
tool built two slightly different PEs. Both meet timing. You report **40.2**,
because the fresh run is the one that the submitted files reproduce with one
command, and it is the one a grader would get.

The third row is the odd one. A *longer* clock period missed timing. At 1.26
ns stage 1 aimed the PE at 1.23 ns and the tool stopped 0.0483 ns short of
it, more than the 0.03 guard could absorb. The tool searches for a good
netlist. It does not find the best one, and a slightly different target sends
the search somewhere else. So "it met timing at 1.24" does not prove it meets
at every longer period. Each period has to be run.

## Where each number is

For the oral, with the folder open:

| number | file | line to point at |
|---|---|---|
| clock period 1.24 | `results.txt` | line 1 |
| slack +0.0301 | `results.txt`, `reports/timing_report_maxsm` | `slack (MET)` |
| slowest path, cell by cell | `reports/timing_report_maxsm` | from `Startpoint` |
| no violations anywhere | `reports/qor_report` | `No. of Violating Paths: 0.00` |
| area 201,734 µm² | `reports/area_report` | `Total cell area` |
| area of one PE, 12,523 µm² | `reports/area_report_hier` | any `g_pe[i].u_pe` row |
| switching 2.41 mW, leakage 4.30 mW | `reports/power_report` | the `Total` row, columns 2 and 3 |
| power box by box | `reports/power_report_hier` | the `g_pe` rows |
| cycle counts | the equivalence test output | "took N clock cycles" |
| the PE alone | `reports/pe_alone_timing`, `_area`, `_power` | |
| the constraints | `dc_synth.tcl` | the "Constraints File" block |
| the two stages | `dc_synth.tcl` | "stage 1" and "stage 2" comments |

## Check yourself

1. In `timing_report_maxsm`, what do the columns `Incr` and `Path` mean? What
   is the first non-zero number in `Incr`, and what is it the delay of?
2. Data arrives at 1.1683. The clock period is 1.24. Why is the slack 0.0301
   and not 0.0717?
3. The examiner changes the period in your head to 1.20 ns and nothing else.
   What would the slack of this path be? Would the design count?
4. Which box of the chip is the critical path in? How can you tell from the
   report? Why do the first sixteen paths of `timing_top20` all have the same
   slack?
5. The PE's RTL has a register called `acc`. Why is there no flip-flop called
   `acc` in the timing report? Why does one PE have 656 flip-flops when the
   RTL describes 303?
6. Give the three kinds of power in the report, one sentence each. Which two
   count for the figure of merit, and what do they add up to?
7. The power report was made without simulating your tests. What does the
   tool assume about a signal nobody described? Name one line in a report
   that shows the assumption.
8. Work out the figure of merit from 28,846 cycles, 1.24 ns, 201,734 µm² and
   6.71 mW. (A calculator is fine. Say each step.)
9. You can make the area 10% smaller or the clock period 10% shorter. Which
   helps the figure of merit more, and what usually spoils part of the gain?
10. What are the two stages of your synthesis script? Why is the PE's clock
    in stage 1 1.21 ns and not 1.24? What does freezing the PE stop the tool
    from doing?
11. In the Part 2 design the report said timing was met at 1.5 ns. Why was
    that not the whole truth?
12. (Harder.) Your 1.24 ns result is 40.2, but an earlier run of the same
    files gave 37.5, and a run at 1.26 ns failed. What do you tell the
    examiner?

## Answers

1. `Incr` is the delay added by that step. `Path` is the total since the
   clock edge. The first non-zero `Incr` is 0.0856, the clock-to-Q delay of
   the launch flip-flop `clk_r_REG116_S6`: the time from its clock pin rising
   to its Q changing.
2. Because the value must be steady one setup time before the edge. The
   capture flip-flop's setup time is 0.0416, so the data is required at
   1.24 − 0.0416 = 1.1984, and 1.1984 − 1.1683 = 0.0301.
3. Required time would be 1.20 − 0.0416 = 1.1584. Slack = 1.1584 − 1.1683 =
   −0.0099: violated, so it would not count. (In a real run at 1.20 the tool
   would build a different netlist. This is only the arithmetic.)
4. In PE 0: both the startpoint and the endpoint begin with `g_pe[0].u_pe`.
   The sixteen PEs are identical copies of one netlist, so each has the same
   path with the same delays, and the sixteen worst paths of the chip are
   that one path sixteen times.
5. Retiming (`compile_ultra -retime`) moved registers through the logic to
   even out the stages, and a moved flip-flop gets a new name starting
   `clk_r_REG`. The product registers were pulled back into the middle of the
   multiplier, where there are more wires than at its output, so more
   flip-flops are needed there.
6. Internal: power spent inside cells when they switch, mostly the
   flip-flops' clock pins. Switching: power spent charging and discharging
   the nets between cells when they change. Leakage: power every cell uses
   all the time, changing or not. Switching and leakage count: 2.41 + 4.30 =
   6.71 mW.
7. That it is 1 half of the time and changes once every ten clock cycles, at
   random; the tool then works out the activity of every net behind it. Any
   of: the warnings at the top of `power_report` ("unannotated primary
   inputs"), a net with static probability 0.500 and toggle rate 0.0826 in
   `pe_alone_power_nets`, or `opd_valid` at 0.424 in `power_nets`.
8. 28,846 × 1.24 = 35,769 ns. 35,769<sup>2.3</sup> = 2.972 × 10<sup>10</sup>.
   × 201,734 = 5.996 × 10<sup>15</sup>. × 6.71 = 4.024 × 10<sup>16</sup>.
   × 10<sup>−15</sup> = 40.2.
9. The period: 0.9<sup>2.3</sup> = 0.785, 21.5% better, against 10% for the
   area. What spoils it: at a shorter period everything toggles more often,
   so switching power rises, and the tool uses bigger cells to meet timing,
   so area and leakage rise. (2.0 → 1.5 ns on the Part 2 design gave 28%, not
   48%.)
10. Stage 1 synthesizes one PE by itself. Stage 2 freezes it and synthesizes
    `top` around sixteen copies, then writes the staff's reports for the
    whole chip. 1.21 is the target minus a 0.03 ns guard, so that small
    differences between the PE alone and the PE in the chip cannot cause a
    violation. Freezing stops the tool from optimizing across the PE's edge:
    it cannot move a register in or out, or resize a PE gate because of what
    is outside.
11. The memories are empty boxes in synthesis, and a path that starts at an
    empty box's output has no starting time, so it is not checked. In Part 2
    the memory words went straight into the multipliers, so the longest path
    (memory, multiplier, adder, `acc`) was never timed. "Met" covered only
    the paths the tool looked at.
12. That the tool searches for a good netlist and does not return the same
    one every time: the same files gave a PE with 7,588 cells in one session
    and 7,485 in another, both meeting timing. You report 40.2 because it is
    the fresh `make synthesize` that the submitted files reproduce. The 1.26
    ns run shows the result also depends on the target in a jumpy way: there
    the PE stage missed its own 1.23 ns target by 0.0483, more than the 0.03
    guard. So every period has to be run. Meeting at 1.24 does not prove
    1.26.
