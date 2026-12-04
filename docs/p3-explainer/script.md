#! Narration for the Part 3 explainer. Format: see scripts/build_p3_explainer.py.
#! Every quoted "text" after @code / @report must exist in that file or the build fails.
#! Numbers come from docs/experiments.md and caddy-runs/. Rebuild: python3 scripts/build_p3_explainer.py

=== v0 | Code version 0 · The Part 2 design | rtl=part2/p3_steps/s1_base/logical | script=part2/unoptimized_verilog/synth/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=The RTL you submitted for Part 2, and how it gets a score
---
@code top.sv
This page walks from the Part 2 design, which scored **708**, to the design you submitted for Part 3, which scores **40.2**. Lower is better. Full credit is 100 or less.

Top left is the Verilog of the current version. Bottom left are the synthesis reports of every run. On the right is the story. Each press of the right arrow adds one step, and the two panes on the left jump to whatever the step is talking about.

The aim: at every step you see **which line of a report** raised a question, and **which line of Verilog** that report line is about.
---
@code top.sv "instruction_memory u_instruction_memory" 
@code top.sv "controller u_controller"
@code top.sv "buffer u_buffer"
@mark "u_instruction_memory" "u_controller" "u_buffer"
@fig docs/chip-course/fig/01/chip.svg "The chip as four boxes (Lecture 01 and 05)."
Start from Lecture 05. `top.sv` has no logic. It is the block diagram written as text: wires, and three boxes plugged into them.

Look at the three highlighted lines. Each has two names: the **module** (`controller`, the kind of box) and the **instance** (`u_controller`, this particular box). Remember the instance names `u_instruction_memory`, `u_controller` and `u_buffer`. The reports never say "the controller". They say `u_controller`.
---
@code top.sv "begin : g_pe" +1
@mark "g_pe" "u_pe"
The fourth box is sixteen copies of the processing element (PE). The `generate` loop is a stamp: one copy of its body for each `i` from 0 to 15.

The label `g_pe` after `begin :` names the copies, and `u_pe` is the instance name inside each. So the sixteen PEs are called `g_pe[0].u_pe`, `g_pe[1].u_pe`, up to `g_pe[15].u_pe`. Those exact strings are what you will see in the timing reports.
---
@code controller.sv "always_ff @(posedge clk, negedge rst_n) begin" #2 +8
The controller holds the instruction being run in a 63-bit register, `cur`. It sends the buffer's half (`buf_inst`, 36 bits) straight out, and the PEs' half (`pe_inst`, 9 bits) through this register, **one cycle later**.

One cycle later, because a memory answers one cycle after it is asked: the buffer reads in cycle 7, the words are on the wires in cycle 8, and the PEs must be told "MAC" in cycle 8.
---
@code buffer.sv "always_ff @(posedge clk, negedge rst_n) begin" +11
@code buffer.sv ") u_output_mem (" +8
@mark "wr_addr" "wr_pending" "u_output_mem"
The buffer is three memories. `u_matrix_mem` (512-bit words) and `u_vector_mem` (32-bit words) are read. `u_output_mem` is written.

Two small registers matter later: `wr_pending` (1 bit: "write the output memory this cycle") and `wr_addr` (16 bits: where). They go to the output memory's `gwen` and `a` pins, and nowhere else.
---
@code processing_element.sv "always_ff @(posedge clk, negedge rst_n) begin" +8
@mark "acc" "out"
Now the PE, the only box that does arithmetic. It has exactly two registers: `acc` (64 bits, the running sum) and `out` (32 bits, the clamped result). That is 64 + 32 = 96 flip-flops per PE.

Both have a reset (`negedge rst_n`). Keep that in mind: a flip-flop with a reset is a different library cell from one without, and the reports show which is which.
---
@code processing_element.sv "acc_next = $signed(acc) + $signed(vector_input)"
@code processing_element.sv "input logic [`PE_INPUT_BITWIDTH-1:0] vector_input" +1
@mark "vector_input" "matrix_input"
This is the line that does the work, shown for INT32: `acc_next` = `acc` + `vector_input` × `matrix_input`.

Read where the operands come from. `vector_input` and `matrix_input` (32 bits each) are **input ports**: they come from the memories (the matrix word directly, the vector word through a small select MUX in the buffer), with no flip-flop on the way. So in one clock cycle a word leaves a memory, goes through a 32 × 32 multiplier, then through a 64-bit adder, and must be ready at `acc`. That is the longest chain of logic in the chip.

The lines above it do the same for INT8 (four 8 × 8 multipliers) and INT16 (two 16 × 16). That is 4 + 2 + 1 = **7 multipliers** per PE, all built, all the time.
---
The score is the **figure of merit** (FoM):

    FoM = (T8 + T16 + T32)^2.3 × Area × Power × 10^-15

    T      = cycles of a test × clock period, in ns
    Area   = total cell area, in µm²
    Power  = switching + leakage, in mW

Two rules. A run counts only if it **meets timing** (worst slack is 0 or more) and the equivalence tests pass. And Power is switching plus leakage, **not** internal power (staff ruling, Ed #351).

Notice the exponent. Area and power enter once. Time enters to the power 2.3. Making the time 10% shorter is worth 0.9^2.3 = 0.785, a 21.5% better score. So the clock period is the first thing to pull on.
---
@code controller.sv "always_ff @(posedge clk, negedge rst_n) begin" #2 +8
@mark "cur"
**Where do the cycle counts come from?** Not from synthesis. Synthesis only builds the chip; it never runs it, so no synthesis file has a cycle count in it. The cycles come from **simulation**: the staff's three equivalence tests run your RTL on a real program, one instruction after another through this controller, and count clock cycles until the program is used up and the chip has gone quiet.

The three tests multiply a matrix by a vector: INT8 a 1024 × 1024 matrix, INT16 512 × 512, INT32 256 × 256.

You can count the cycles by hand (Lecture 00, section 6). The PEs work through the matrix one **tile** of rows at a time. A PE holds 4 rows in INT8, 2 in INT16 and 1 in INT32, so with 16 PEs a tile is 64, 32 or 16 rows, and each test has 16 tiles (1024 ÷ 64 = 512 ÷ 32 = 256 ÷ 16 = 16). A tile costs one MAC per column plus 3 more steps (CLR, OUT, WRITE). Starting up and finishing add 8 cycles:

    INT8    16 tiles × (1024 + 3) + 8   = 16,440
    INT16   16 tiles × (512 + 3)  + 8   =  8,248
    INT32   16 tiles × (256 + 3)  + 8   =  4,152
    total                                 28,840

The simulator reports exactly these numbers (`make eq` writes them to `build/eq/results.tsv`, and the official VCS run on caddy agrees). Because `results.txt` doesn't have them, the log writes them next to each run, in its "Cycles 8/16/32" column.

Two things follow for Part 3. Changing the clock period changes T but not the cycles. And an RTL change only changes the cycles if it changes how many steps the program takes: the pipeline registers added later cost 2 cycles per test (16,440 → 16,442), and 64 PEs would cut each test to 4 tiles.
---
@code dc_synth.tcl "create_clock $CLK -period $CLK_PERIOD"
@code dc_synth.tcl "compile_ultra -retime -timing_high_effort_script"
Where do area, power and "meets timing" come from? From **synthesis**: a program (Design Compiler) reads the RTL and replaces it with small ready-made circuits called **cells** (a NAND, a full adder, a flip-flop) from a library. The staff's script `dc_synth.tcl` drives it. It is the last tab above the code.

Two lines matter most. `create_clock` tells the tool the clock period. `compile_ultra` does the work: it picks cells so that every path between two flip-flops fits in that period.

`-retime` allows **retiming**: the tool may slide a row of flip-flops forward or backward through logic to even out the stages, as long as the circuit computes the same thing. Retimed flip-flops get new names. That will matter in a minute.
---
@code dc_synth.tcl "./macros/array.sv"
@mark "./macros/array.sv"
One more line of the script, easy to miss. The file list takes `buffer.sv`, `controller.sv` and the others from `../logical/`, but `array.sv`, the memory, from `./macros/`.

That `macros/array.sv` is a module with ports and nothing inside. So in synthesis all four memories are **empty boxes** (the tool calls them black boxes). They have no area, no power and, importantly, **no timing**. Hold on to this.
---
@report base-p16-t2.0/results.txt "2.000" +7
@score base-p16-t2.0
**Run 0** (row 0 of the log): the Part 2 design at the handout's 2.0 ns. Its folder is `base-p16-t2.0`, and `results.txt` is the whole result in eight lines: the period, an error flag, the worst slack, the power table's Total row, leakage, and the area.

Work the score by hand. The cycles are the simulation counts from the "Where do the cycle counts come from?" step above; everything else is in this file:

    cycles  16,440 + 8,248 + 4,152        = 28,840   (from simulation)
    time    28,840 × 2.0 ns               = 57,680 ns
    power   39.725 + 3.837 mW             = 43.56 mW   (switching + leakage)
    FoM     57,680^2.3 × 182,295 × 43.56 × 10^-15
          = 8.92e10 × 182,295 × 43.56 × 10^-15 = 708

The 47.86 mW of internal power in the same row is not counted.
---
@report base-p16-t2.0/reports/timing_report_maxsm "slack (MET)"
@report base-p16-t2.0/reports/timing_report_maxsm "library setup time" +1
The timing report shows the slowest path the tool found. **Slack** is how early the data is: the time it has to arrive by, minus the time it does arrive. Here: 0.0001 ns. Met, with nothing to spare.

Does that mean 2.0 ns is the limit? No. The tool only has to *meet* the period. Once a path fits, it stops making that path faster and swaps in smaller, weaker cells to save area and power, until the path just barely fits again. So slack lands near 0 at almost any period the design can reach. A slack of 0.0001 at 2.0 ns says nothing about 1.5 ns. You have to run it.
---
@report base-p16-t2.0/reports/timing_report_maxsm "Startpoint:" +3
@code top.sv "begin : g_pe" +1
@mark "g_pe[6]" "u_pe" "g_pe"
First lesson in reading a path. Look at where it starts and ends:

`g_pe[6].u_pe/clk_r_REG1300_S1` to `g_pe[6].u_pe/clk_r_REG734_S21`

Read the name left to right like a folder path. `g_pe[6]` is copy number 6 of the `generate` loop in `top.sv`. `u_pe` is the instance inside it. Everything after the `/` is a cell inside that instance. Both ends begin with `g_pe[6].u_pe`, so **the slowest path is entirely inside PE 6**, which means the code to look at is `processing_element.sv`.
---
@report base-p16-t2.0/compile.log "in routine processing_element line 94" .. "acc_reg"
@code processing_element.sv "always_ff @(posedge clk, negedge rst_n) begin" +8
@mark "acc_reg" "out_reg" "line 94"
But `clk_r_REG1300_S1` is not a name in your Verilog. What is it?

`compile.log` is everything the tool printed. Early on, for each `always_ff`, it prints a table called "Inferred memory devices": the flip-flops it found. This one says: in `processing_element`, at `line 94`, a 32-bit `out_reg` and a 64-bit `acc_reg`. Line 94 is the `always_ff` highlighted above, and the tool has added `_reg` to your signal names. So at this point the tool still calls them `acc_reg[63]` down to `acc_reg[0]`.
---
@report base-p16-t2.0/compile.log "Retiming is enabled"
@report base-p16-t2.0/compile.log "Pipeline detection aborted"
Then retiming runs. A flip-flop that retiming has moved no longer holds `acc` or any other signal you named. It holds some value from the middle of the logic. So the tool gives it a made-up name: `clk_r_REG` and a number.

That is why the path's two ends are not called `acc_reg`. The rule for the rest of this page: **when the flip-flop names are gone, use the two things that survive: the hierarchy prefix (`g_pe[6].u_pe/`) and the cell types along the path.**

(The second highlighted line: the tool notes that `acc_reg[63]` is on a feedback loop, because `acc` feeds its own next value. Remember that for later too.)
---
@report p16-t1.5/results.txt "1.5" +7
@score p16-t1.5
**Run 1**: the same RTL, clock period 1.5 ns. Nothing else changed. It meets timing, again with 0.0001 to spare, and scores **511**.

Check that against what you would expect:

    time term   (1.5 / 2.0)^2.3            = 0.516
    power       59.25 / 43.56              = 1.36   (everything switches more often,
                                                     and the tool used bigger cells)
    area        187,533 / 182,295          = 1.03
    together    0.516 × 1.36 × 1.03        = 0.72
    FoM         708 × 0.72                 = 511    (27.8% better)

The time term alone would have given 48% better. A faster clock is paid for in power.
---
@report p16-t1.0/results.txt "slack (VIOLATED)"
@score p16-t1.0
**Run 2**: the same RTL at 1.0 ns. Now the slack is **negative**: −0.3604. The slowest path arrives 0.36 ns too late. The run does not count, and the number in brackets is only what the score would have been.

It still tells you something: the limit of this design, built this way, is about 1.0 + 0.36 = **1.36 ns**.
---
@report p16-t1.0/reports/timing_report_maxsm "Startpoint:" .. "data arrival time"
@mark "FA_X1" "clk_r_REG275_S12"
Look at this run's slowest path. The names start with `clk_r_REG275_S12` and `U93831`. There is **no `g_pe[...]` prefix**. Is this path outside the PEs?

No. This is the second lesson: the prefix is only there if the tool kept the module as a separate box. The log of this run has sixteen lines like `Ungrouping hierarchy g_pe[0].u_pe`, one per PE: under the tight clock the tool dissolved the PEs into `top` to optimize across their edges. Cell number 93,831 could not be in the small control logic anyway.

So only the cell types are left. `FA_X1` is a **full adder** (adds three bits). Six of them in a row is the look of a multiplier's insides or of several numbers being added. After them come `OAI21` and `AOI21` alternating: the usual shape of a carry running along an adder. This is arithmetic.
---
@report p16-t1.0/compile.log "Ungrouping hierarchy g_pe[0].u_pe"
@mark "g_pe[0].u_pe"
Here is that log line. Whenever a path name has lost its prefix, search `compile.log` for "Ungrouping": it lists every module the tool dissolved.

It also explains something in the earlier runs. A few lines above the first of these, every run's log says that `u_controller`, `u_buffer` and `u_instruction_memory` were ungrouped. So a cell with no prefix at all, in a run where the PEs kept theirs, is in the controller, the buffer or the instruction memory's logic.
---
@chart base-p16-t2.0="Part 2, 2.0 ns" p16-t1.5="same RTL, 1.5 ns" p16-t1.0="same RTL, 1.0 ns"
@score p16-t1.5
So far: one knob (the clock), one better score. Before building on 511, read the log of that run once from top to bottom. A synthesis tool does not only build what you wrote. It also **deletes** what it decides nobody needs, and it says so.
---
@report p16-t1.5/compile.log "The register 'u_buffer/wr_addr_reg[15]' will be removed"
@code buffer.sv "wr_addr    <= buf_inst.mema_offset;"
@code buffer.sv "logic [`MEM2_ADDR_WIDTH-1:0]          wr_addr;"
@mark "u_buffer" "wr_addr_reg[15]" "wr_addr"
It says this once for each of the 16 bits, from `[15]` down to `[0]`:

`The register 'u_buffer/wr_addr_reg[15]' will be removed. (OPT-1207)`

Map it back, piece by piece. `u_buffer` is the instance in `top.sv`, so the file is `buffer.sv`. `wr_addr_reg` is the tool's name for the register behind your signal `wr_addr` (your name plus `_reg`). `[15]` is bit 15 of its 16 bits. The line that makes this register is the highlighted `wr_addr <= buf_inst.mema_offset;`.

The tool is deleting the register that holds the address of every write to the output memory.
---
@code buffer.sv ") u_output_mem (" +8
@report p16-t1.5/compile.log "The register 'u_buffer/wr_pending_reg' will be removed"
@mark "wr_addr" "wr_pending" ".q()"
Why would it? Follow `wr_addr` in the code: its only reader is the `a` pin of `u_output_mem`. And `u_output_mem` is an empty box whose output `.q()` is connected to nothing. `top` has no output ports either.

A tool that finds logic whose result nobody can ever see removes it. Nobody reads the output memory, so nothing that only feeds it is needed: not `wr_addr`, not `wr_pending` (the second highlighted log line), not the write path.
---
@report p16-t1.5/reports/design_check "cell 'g_pe[0].u_pe' does not drive any nets"
@code top.sv ".vector_output(output_data"
@mark "g_pe[0].u_pe" "vector_output"
It goes further. `reports/design_check` lists what the tool finds odd about the finished design:

`cell 'g_pe[0].u_pe' does not drive any nets. (LINT-1)`

"Does not drive any nets" means that, after the cleanup, no wire in `top` is driven by this PE any more. In `top.sv` a PE's only output is `vector_output`, which goes to `output_data` and then only into the output memory. With the memory gone, the PEs' outputs go nowhere. The same file says so from the inside too: `port 'vector_output[31]' is not connected to any nets`, for all 16 × 32 = 512 output bits.

How much logic the tool cut inside the PEs we did not measure (the area of this run and the next differ by only 0.1%). What is certain: **511 is the score of a chip whose write path was deleted**. Not a fair baseline.

=== v1 | Code version 0 + one script line · Keep the output memory | rtl=part2/p3_steps/s1_base/logical | script=caddy-runs/s1_base-p16-t1.5/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=Same RTL. One line added to the synthesis script. The honest baseline: 517
---
@code dc_synth.tcl "set_dont_touch [get_cells u_buffer/u_output_mem]"
@mark "u_buffer/u_output_mem"
The fix is one line in the script, not in the RTL (the staff suggested it, Ed #297).

`set_dont_touch` tells the tool: leave this cell exactly as it is. The cell is named the same way as in the reports: `u_buffer/u_output_mem`, the instance `u_output_mem` inside the instance `u_buffer`. With the memory kept, everything that feeds it has a reader again and stays.
---
@report s1_base-p16-t1.5/results.txt "1.5" +7
@score s1_base-p16-t1.5
**Run 3** (`s1_base-p16-t1.5`): 1.5 ns again, with that line. The log no longer removes `wr_addr_reg` or `wr_pending_reg`.

    area    187,730 vs 187,533 µm²    +0.1%
    power   59.82 vs 59.25 mW         +1.0%
    FoM     517 vs 511                1.1% worse

A little worse, because the write path now exists. **517 is the baseline** every later step is compared with.
---
@report s1_base-p16-t1.5/reports/timing_report_maxsm "Startpoint:" +3
@code top.sv "begin : g_pe" +1
@mark "g_pe[3]" "u_pe" "g_pe"
Now read this run's slowest path properly, because the next design decision comes out of it.

Start `g_pe[3].u_pe/clk_r_REG1696_S1`, end `g_pe[3].u_pe/clk_r_REG1379_S15`. Same reading as before: both inside PE 3, both retimed flip-flops with made-up names. The file is `processing_element.sv`.
---
@report s1_base-p16-t1.5/reports/timing_report_maxsm "U5626/S (FA_X1)" .. "data arrival time"
@code processing_element.sv "always_ff @(posedge clk, negedge rst_n) begin" +8
@mark "FA_X1" "DFFR_X1" "negedge rst_n"
Now the cells. Each line of the report is one pin of one cell, and the name in brackets is the cell type.

- `U5626/S (FA_X1)`: one full adder.
- Then `NOR2`, `OAI21`, `AOI21`, `OAI21`, `AOI21` and so on: a carry running along an adder.
- The path ends at the `D` pin of a `DFFR_X1`. `DFF` is a flip-flop. The `R` means it has a reset.

Which flip-flops in a PE have a reset? Only the ones in the highlighted `always_ff`, the one with `negedge rst_n`: `acc` and `out`. So this path **ends at `acc` or `out`** (or a flip-flop retiming made out of them). And the second half of it is an adder. The most likely reading: `acc` going round through an addition back into `acc`. The names cannot confirm more than that.
---
@code processing_element.sv "acc_next = $signed(acc) + $signed(vector_input)"
@report s1_base-p16-t1.5/reports/timing_report_maxsm "U38/ZN (OR2_X4)" .. "U5626/S (FA_X1)"
@mark "FA_X1" "vector_input" "matrix_input"
Now ask the question that matters. **Where is the multiplier?**

From the RTL you expect the slowest path to be: memory word, through a 32 × 32 multiplier, through the adder, into `acc`. A 32 × 32 multiplier is a deep stack of full adders. This path has **one** `FA_X1` before its carry chain. The run at 1.0 ns had six in a row. This one does not look like a path through a multiplier at all.

And look at where it starts: at a flip-flop inside the PE. The multiplier's operands are `vector_input` and `matrix_input`. No flip-flop inside the PE drives those. They come in through the ports, from the memories' side.

So the worst path the tool reports is *not* the path you know is the longest. Why not?
---
@report s1_base-p16-t1.5/compile.log "Cell 'u_buffer/u_vector_mem' has no timing information" +1
@code dc_synth.tcl "./macros/array.sv"
@mark "u_buffer/u_vector_mem" "u_buffer/u_matrix_mem"
Because of the empty boxes. To check a path the tool needs a **starting time**: a clock edge at a flip-flop, or an input of the chip with an input delay. The output of an empty box is neither.

The log says it in its own words: `Cell 'u_buffer/u_vector_mem' has no timing information. Treating it like an external module.` The line above says the same of `u_matrix_mem`.

So here is a suspicion: **a path that starts at a memory output is never checked.** In this RTL the memory words go straight into the multipliers. If that is right, "timing met at 1.5 ns" was only ever about the paths the tool looked at, and the multiplier was not one of them.
---
@report s1_base-p16-t1.5/reports/power_report "clock_network"
@report s1_base-p16-t1.5/reports/power_report "Total  "
@mark "clock_network"
The power report has a second oddity. It splits power into groups. Read the `clock_network` row: internal 54.4 mW, **switching 44.3 mW**, total 101.2 mW, 81% of everything. The whole chip's switching power is 55.8 mW, so 44.3 of it is filed under "clock network".

That cannot be the clock. At this stage the clock is ideal: no clock wiring has been built. And the chip has under 2,000 flip-flops.

We do not know exactly why the tool files it there. The working guess: the big logic fed straight from the empty boxes (the multipliers, the accumulate) is what ends up in that group, because the tool cannot tell what those wires are.
---
@score s1_base-p16-t1.5
Two clues, one guess: the memory-to-multiplier logic is neither timed nor accounted for properly.

A guess needs a test. If you put a row of flip-flops between the memories and the multipliers, the multiplier's path would start at a flip-flop. Then two things should happen:

- the multiplier gets timed, and 1.5 ns gets **harder** to meet;
- the `clock_network` number **collapses**, because that logic now sits between ordinary flip-flops.

That is the next version.

=== v2 | Code version 1 · Registers around the multiplier (s2_pipeline) | rtl=part2/p3_steps/s2_pipeline/logical | script=caddy-runs/s2_pipeline-p16-t1.5/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=Register the operands and the products, so the multiplier is timed
---
@code processing_element.sv "logic [`PE_INPUT_BITWIDTH-1:0] m_q, v_q;" +5
@mark "m_q" "v_q"
Watch the code change. Green lines are new in this version, and a green dot on a tab means that file changed.

The first addition: two 32-bit registers, `m_q` and `v_q`. On every clock edge they copy `matrix_input` and `vector_input`. No reset, no condition. From here on the multipliers read `m_q` and `v_q`, never the ports.
---
@code processing_element.sv "always_ff @(posedge clk)" #2 +1
@code processing_element.sv "`MODE_INT32: acc_next = acc + prod_q;"
@mark "prod_q"
The second addition is on the other side: the products are stored in a 64-bit register, `prod_q`, and the MAC lines now add `prod_q` (the INT32 one is highlighted).

    Part 2:   memory ──────────────► multiply ─► add ─► acc
    now:      memory ─► [m_q, v_q] ─► multiply ─► [prod_q] ─► add ─► acc

The multiplier now sits between two rows of flip-flops that live in the PE. Its path has a start and an end, so the tool has to check it. And the adder has a cycle to itself.
---
@code controller.sv "logic [PW*(LAT+1)-1:0] pe_pipe;" .. "assign pe_inst_valid"
@mark "pe_pipe" "mul_inst" "LAT"
A MAC's operands now take two more cycles to reach the adder. The instruction that says "add" has to arrive two cycles later too, or the PE would add the wrong product.

So the controller's one `pe_inst` register becomes a **row** of them, written as one wide register `pe_pipe`. A PE instruction is 9 bits (2 opcode + 2 mode + 5 value). With `LAT` = 2 the row is 3 stages × 9 bits = 27 flip-flops. Each clock edge, every stage takes the stage below it and stage 0 takes the new instruction.

`mul_inst` is stage 1: the instruction whose operands are being multiplied now. `pe_inst` is stage `LAT`: the instruction to act on now.
---
@code buffer.sv "logic [LAT:0]          wr_pipe;" .. "assign wr_addr"
@mark "wr_pipe" "wr_addr_pipe"
The WRITE has to wait as well. The PEs' OUT result now appears `LAT` cycles later, so the buffer delays `wr_pending` and `wr_addr` in the same kind of row: the write happens 1 + `LAT` cycles after the WRITE instruction.
---
@code top.sv "localparam int LAT = 2;"
@mark "LAT"
`top.sv` sets `LAT` in one place and passes it to the controller, the buffer and every PE.

The cost in cycles: every test takes **2 more**. 16,442 + 8,250 + 4,154 = 28,846 instead of 28,840. That is 0.02%. It does not matter.
---
@report s2_pipeline-p16-t1.5/results.txt "1.5" +7
@score s2_pipeline-p16-t1.5
**Run 4** (`s2_pipeline-p16-t1.5`), same 1.5 ns:

    slack   −0.1732                    fails
    area    235,404 vs 187,730 µm²     +25%
    power   75.67 vs 59.82 mW          +26%

Bigger, hungrier, and it no longer meets timing. First prediction confirmed: the tool is now fighting to make a multiplier fit in 1.5 ns, with bigger and faster cells, and losing by 0.17 ns.
---
@report s2_pipeline-p16-t1.5/reports/timing_report_maxsm "Startpoint:" .. "data arrival time"
@mark "FA_X1" "g_pe[6].u_pe"
The slowest path is again inside a PE, `g_pe[6].u_pe`. Count the `FA_X1` cells: four full adders in series, then the gates of a final addition. This time the path does go through multiplier logic. It arrives at 1.6397 ns and had to be there by 1.4664.
---
@report s2_pipeline-p16-t1.5/reports/power_report "clock_network"
@report s2_pipeline-p16-t1.5/reports/power_report "combinational"
@mark "clock_network" "combinational"
And the second prediction. The `clock_network` row:

    version 0:   101.2 mW     (81% of all power)
    version 1:   0.098 mW     (0.06%)

It collapsed. The same logic now shows up where it belongs, under `combinational`: 83.5% of the power.

So both clues meant what we guessed. **In version 0 the multiplier was never timed.** "Timing met at 1.5 ns" was true only of the paths the tool checked. 517 is the number the staff's flow reports for that RTL, but a real chip could not have run at that clock.
---
@score s2_pipeline-p16-t1.5
This version is worse on paper (it would be 820, and it does not count). It is the first one that is honest. The job now is to make this pipeline cheap enough and fast enough to beat 517 for real.

Where is the cost? In the arithmetic the PE builds but mostly does not use. Two targets: the rounder, then the multipliers.

=== v3 | Code version 2 · One shared rounder (s3_rnd) | rtl=part2/p3_steps/s3_rnd/logical | script=caddy-runs/s3_rnd-p16-t1.5/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=Seven copies of the rounding logic become one
---
@code processing_element.sv "function automatic logic [63:0] round_lanes"
@mark "round_lanes"
The old code called `round_lane` once per lane per mode: four times for INT8, twice for INT16, once for INT32. Seven copies of a shifter and an adder. The three tests never run RND, but the specification requires it, so it has to stay. For the score it is pure cost.

All three modes do the same thing to the same 64 bits of `acc`: shift each lane right, look at what fell off, add 1 if it rounds up. Only the lane boundaries differ. So `round_lanes` builds the shifter **once**, 64 bits wide, and is told where the lanes end.
---
@code processing_element.sv "acc_next = round_lanes(acc"
@mark "round_lanes"
And the three-way `case` that called the old function is now this one line.
---
@report s3_rnd-p16-t1.5/results.txt "1.5" +7
@score s3_rnd-p16-t1.5
**Run 5** (`s3_rnd-p16-t1.5`):

    area    230,509 vs 235,404 µm²     −2%
    power   74.19 vs 75.67 mW          −2%
    slack   −0.0640                    still fails

A small gain, because the rounder was never the big part of a PE. The multipliers are.

=== v4 | Code version 3 · Four multipliers instead of seven (s4_mult) | rtl=part2/p3_steps/s4_mult/logical | script=caddy-runs/s4_mult-p16-t1.5/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=The biggest single saving in area and power, and the reports that show why it still fails
---
@code processing_element.sv "assign p0 = a0 * b0;" +3
@mark "p0" "p1" "p2" "p3"
@fig docs/chip-course/fig/08/four-multipliers.svg "Which multiplier serves which lane in each mode (Lecture 08)."
A PE had seven multipliers wired to the same input bits. In any one mode most of them compute products that are thrown away.

The idea: a big multiplier can do a small multiplication. −3 × 5 is −15 whether the numbers are written in 8 bits or 32. So there are now exactly four multiplications in the file, the four highlighted lines: `p0` is 32 × 32, `p1` is 16 × 16, `p2` and `p3` are 8 × 8. The 32 × 32 one also serves lane 0 of INT16 and of INT8. The 16 × 16 one also serves lane 1 of INT8.
---
@code processing_element.sv "assign a0 = mul8" +7
@mark "mul8" "mul16"
How a small lane uses a big multiplier: its two operands are **sign-extended** to the multiplier's width (`32'($signed(va[7:0]))` writes an 8-bit number in 32 bits without changing its value). The multiplier then multiplies the same two numbers, and the low bits of its product are the lane's product.

`mul8` and `mul16` are one-bit flags, "this is INT8" and "this is INT16", decoded from `mul_inst`.
---
@code processing_element.sv "assign mb = "
@mark "is_pass"
PASS (copy the vector into `acc`) no longer has wires of its own. For a PASS the matrix operand is replaced by the number 1 in every lane, and vector × 1 is the vector. One more use of the same multipliers.
---
@code processing_element.sv "function automatic logic [63:0] add_lanes" .. "endfunction"
@mark "cross_inner" "cross_middle"
The seven adders became one function, too, used by MAC and by the rounder. `add_lanes` is a single 67-bit `+`: the 64 bits, with one extra bit slipped in between each pair of 16-bit segments. If the extra bit is 0 a carry stops there, if it is 1 the carry passes. So the same adder is four 16-bit adders in INT8, two 32-bit adders in INT16, or one 64-bit adder in INT32.
---
@code buffer.sv "always_comb begin" +20
The buffer changed in this step as well: the vector side is written out directly, doing the same job as the staff's `vector_decoder` module without its latches.
---
@report s4_mult-p16-t1.5/results.txt "1.5" +7
@score s4_mult-p16-t1.5
**Run 6** (`s4_mult-p16-t1.5`), compared with the seven-multiplier version at the same 1.5 ns:

    area    170,989 vs 230,509 µm²     −26%
    power   43.35 vs 74.19 mW          −42%
    slack   −0.2373                    still fails

The biggest single saving so far. Worth keeping. But it still fails, and by more than before (−0.24 against −0.06). The timing report says why.
---
@report s4_mult-p16-t1.5/reports/timing_report_maxsm "Startpoint:" +3
@mark "clk_r_REG2989_S4" "g_pe[12].u_pe"
Read the two ends. The endpoint is inside `g_pe[12].u_pe`. The startpoint is `clk_r_REG2989_S4`, with **no prefix at all**.

Apply the rule from the Ungrouping line: the PEs kept their names in this run, so a flip-flop with no prefix is in `top` itself, in what used to be the controller, the buffer or the instruction memory's logic. For the first time, the slowest path **starts outside the PE**.
---
@report s4_mult-p16-t1.5/reports/timing_report_maxsm "g_pe[12].u_pe/vector_input[20] (processing_element_LAT2_3)" 
@code processing_element.sv "input logic [`PE_INPUT_BITWIDTH-1:0] vector_input"
@mark "vector_input[20]" "vector_input" "processing_element_LAT2_3"
A few lines further down the path, right after the starting flip-flop and one buffer, is a line that is not a cell:

`g_pe[12].u_pe/vector_input[20] (processing_element_LAT2_3)`

The type in brackets is not a library cell. It is your module, `processing_element` (with `LAT` = 2, and a number the tool adds to tell its copies apart). And `vector_input[20]` is a **port** of it. A line like this marks the place where the path crosses the wall of a module. Here it enters PE 12 through bit 20 of `vector_input`, the port highlighted in the code.
---
@report s4_mult-p16-t1.5/reports/timing_report_maxsm "U1520/S (HA_X1)" .. "U6432/CO (FA_X1)"
@code processing_element.sv "assign p0 = a0 * b0;" +3
@mark "FA_X1" "HA_X1" "/CO"
And after the wall: a half adder (`HA_X1`), then **seven full adders**, the last six linked from one's `CO` (carry out) to the next. That is a multiplier.

So in one clock cycle this path leaves a flip-flop in `top`, enters the PE, and goes through a whole multiplier to a flip-flop on the far side of it. It arrives at 1.7061 ns and had to be there by 1.4688.
---
@report s4_mult-p16-t0.8/reports/timing_report_maxsm "g_pe[0].u_pe/mul_inst[opcode][0]" +3
@code processing_element.sv "assign mul8"  +2
@mark "mul_inst[opcode][0]" "mul_inst"
Would a tighter target make the tool try harder? **Runs 7 and 8**: the same design at 1.0 ns (misses by 0.54) and at 0.8 ns (misses by 1.06). No.

The 0.8 ns report has the same shape, through a different door. Start: a flip-flop in `top`. Then the wall: `g_pe[0].u_pe/mul_inst[opcode][0]`. That is bit 0 of the opcode of `mul_inst`, the instruction copy the controller sends for the multiply. In the PE it is decoded by the highlighted lines into `mul8`, `mul16` and `is_pass`, which choose the operands, which go through the whole multiplier. All in one cycle.
---
@report s4_mult-p16-t1.5/compile.log "Lower bound estimate"
@report s4_mult-p16-t1.5/compile.log "Retiming top (top)"
The 1.5 ns and 0.8 ns paths have one shape: **they start at a flip-flop outside the PE, come in through a port, and still have the whole multiplier ahead of them.** (At 1.0 ns the worst path is inside a PE, from the operand registers through the multiplier: 1.50 ns.)

Why did retiming not fix that? The log shows the tool retimed the whole chip at once (`Retiming top (top)`). The estimate it printed when it finished moving registers was 2.94 ns. That is the tool's own rough model, not a measurement (the finished path is 1.71 ns), but it shows the tool knew it was far from 1.5. The log does not say why it could not do better.

A caution for the oral. Our notes explain this as "retiming cannot move a register across a module boundary". The reports do not fully back that up as a rule: in the 1.5 ns run the starting flip-flop sits in `top` right in front of `vector_input`, a place where the RTL has no register at all. What the reports do show, for certain, is the shape of the path that was too slow.
---
@fig docs/chip-course/fig/08/worst-path.svg "The path the tool could not make fast, and the fix (Lecture 08)."
@score s4_mult-p16-t1.5
So do not leave the PE's edge to the tool. Design it:

- every fact the multiplier needs (which mode, is it a PASS) gets its **own flip-flop inside the PE**, next to the operand registers, so that every long path starts inside the PE;
- give the multiply a **second row of product registers**, so retiming has something to slide into the middle of the multiplier.

(Later, with the two-stage flow of the next version, this design did meet timing, at 2.2 ns, for a FoM of 710: worse than 517. Not because it is slower than version 0, but because here the multiplier is timed and there it never was.)

=== v5 | Code version 4 · Decode inside the PE, 3 stages (s5_local) | rtl=part2/p3_steps/s5_local/logical | script=caddy-runs/s5_local-p16-t1.0-l3/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=Every long path starts inside the PE. Then: the tool does better on one PE than on sixteen
---
@code processing_element.sv "logic                          mul8, mul16, is_pass;" +8
@mark "mul8" "mul16" "is_pass" "opd_inst"
The multiplier's three flags are now **registers**, written at the same clock edge as `m_q` and `v_q`. They are decoded from a new input, `opd_inst`: the instruction whose operands are on the input ports in this cycle.

So in the next cycle the multiplier has its operands and its "which mode" bits side by side, all from flip-flops inside the PE. Only a few gates of decode sit between the port and those flip-flops.
---
@code processing_element.sv "logic                           c_rnd, c_mac, c_out, c_pass, c_clr;" .. "c_shift <= pe_inst.value;"
@mark "c_rnd" "c_mac" "pe_inst"
The same treatment for the other end. The PE now gets `pe_inst` **one cycle early** and stores the decision in five one-bit flags (`c_rnd`, `c_mac`, `c_out`, `c_pass`, `c_clr`) plus the mode (2 bits) and the shift amount (5 bits): 12 flip-flops. The big `always_comb` below tests those flags and no longer looks at `pe_inst` itself.
---
@code controller.sv "assign opd_inst      = pe_pipe[PW*0 +: PW];" +2
@mark "opd_inst" "pe_inst"
The controller only changes which stage of its row each wire is tapped from. `opd_inst` is stage 0. `pe_inst` is stage `LAT` − 1, one stage earlier than before, because the PE's own flag register now adds the last cycle.
---
@code processing_element.sv "logic [AW*(LAT-1)-1:0] prod_pipe;" .. "assign prod_q"
@code top.sv "localparam int LAT = 3;"
@mark "prod_pipe" "LAT"
And the product register becomes `LAT` − 1 rows. With `LAT` = 3 that is two 64-bit rows, and the second one just makes the product wait a cycle.

That is on purpose. **The spare row is there for retiming.** The tool can slide it back into the middle of the multiplier, so the multiply is spread over two clock cycles. Cycle count: unchanged from version 1 (28,846), because the controller's tap moved one stage earlier.
---
@report s5_local-p16-t1.0-l3/results.txt "slack"
@score s5_local-p16-t1.0-l3
**Run 9** (`s5_local-p16-t1.0-l3`): the whole chip, the staff's flow, target 1.0 ns. It misses by 0.6590. The path arrives at 1.6176 ns, so this chip runs at about **1.62 ns**. Worse than version 0's 1.5.
---
@report s5_local-p16-t1.0-l3/reports/timing_report_maxsm "Startpoint:" .. "data arrival time"
@mark "FA_X1" "g_pe[15].u_pe"
Read the path. Both ends are inside `g_pe[15].u_pe`: the edge problem is gone, as designed. But count the `FA_X1` cells: **seven** full adders between two flip-flops. That is still close to a whole multiplier in one stage. The spare row of registers did not end up in the middle of the multiplier.
---
@report s5_local-p16-t1.0-l3/compile.log "Lower bound estimate"
The log agrees. After retiming the whole chip, the tool's own estimate is `Lower bound estimate = 2.14`. It did not find a good place for the registers.

A thought: the chip is sixteen identical PEs. The tool is not solving one small problem. It is solving sixteen copies of it at once, in one flat piece of 100,000 cells, with the control logic mixed in. What does it do with **one** PE?
---
@set dc_synth.tcl caddy-runs/pe/s5_local-l3-t1.0/dc_synth.tcl
@code dc_synth.tcl "# One PE alone is the top design" +2
An experiment script: the same rules as the staff's (same clock command, same wire-load model, same input rule), but pointed at one `processing_element` instead of `top`.

One rule bites harder here. The staff's script says every input arrives three quarters of a period after the clock edge. For `top` that hardly matters, since it has almost no inputs. For a PE alone, every port is an input, so each input path gets only the last quarter of the period.
---
@report pe/s5_local-l3-t1.0/reports/timing_report_maxsm "Startpoint:" +3
@report pe/s5_local-l3-t1.0/reports/timing_report_maxsm "slack (VIOLATED)"
@code processing_element.sv "assign p0 = a0 * b0;" +3
@mark "mult_x_7" "clk_r_REG391_S2"
@score pe/s5_local-l3-t1.0
**Run 10** (`pe/s5_local-l3-t1.0`): one PE, target 1.0 ns. It misses by only 0.1474: the PE alone reaches about **1.15 ns**. The same PE, inside the flat chip, reached 1.62.

And look at the startpoint: `mult_x_7/clk_r_REG391_S2`. `mult_x_7` is a name the tool gives to a multiplier it built from one of your `*` lines. The start of the slowest path is a retimed flip-flop **inside a multiplier**. So retiming did move registers into the middle of the multiply, which is what the spare row was written for.
---
@report pe/s5_local-l3-t1.0/compile.log "Lower bound estimate"
The log of the PE-alone run: `Lower bound estimate = 1.39`, against 2.14 for the flat chip. Same RTL. One small problem solved well beats sixteen copies solved badly.
---
@set dc_synth.tcl caddy-runs/s5_local-p16-t1.3-l3-bu/dc_synth.tcl
@code dc_synth.tcl "# ---- stage 1" .. "eval compile_ultra $CU_OPTS"
@mark "PE_GUARD" "PE_PERIOD"
So make that the flow. This is **bottom-up synthesis**, and the script changes (green lines).

**Stage 1**: synthesize one PE by itself, under the staff's own rules applied to the PE's ports. It aims 0.03 ns below the real clock (`PE_GUARD`), so that small differences between "alone" and "inside the chip" cannot become a violation.
---
@code dc_synth.tcl "# ---- stage 2" .. "eval compile_ultra $TOP_OPTS"
@mark "set_dont_touch"
**Stage 2**: go back to `top`, freeze the finished PE with `set_dont_touch` (the same command that saved the output memory), and synthesize what is left: the controller and the buffer. All sixteen PEs are now the same netlist.

Then the staff's report commands run on the whole of `top`, exactly as before. Every number in `results.txt` is still measured on the whole chip. The staff allow this if the report explains it (Ed #309, #336).
---
@report s5_local-p16-t1.3-l3-bu/results.txt "1.3" +7
@score s5_local-p16-t1.3-l3-bu
This version, bottom-up, at 1.3 ns (`s5_local-p16-t1.3-l3-bu`, row 22: run a little later, to have a valid number for this step):

    slack   +0.0045                    met
    area    194,797 µm²
    power   44.93 + 4.09 = 49.01 mW
    FoM     316                        39% better than 517

The first design here that honestly beats the baseline, with a multiplier that is really timed. Mostly the time term did it, (1.3 / 1.5)^2.3 = 0.72, and power fell too, from 59.82 to 49.01 mW (× 0.82).
---
@report pe/s5_local-l3-t1.0/reports/power_report "Power Group" .. "Total  "
@mark "combinational" "register"
Time is in hand. What is left is power, so ask the power report where it goes. For one PE (`pe/s5_local-l3-t1.0`), the Switching column:

    combinational   3.93 mW     nets driven by gates
    register        0.55 mW     the outputs of the 644 flip-flops
    total           4.48 mW

Almost nine tenths of the counted switching power is on nets driven by gates, and in a PE most of the gates are the multipliers (the next version tests that). A multiplier has no clock: whenever its inputs change, a wave of changes runs through its thousands of gates, whether or not anybody wants the product.

=== v6 | Code version 5 · Operand isolation (s6_isolate) | rtl=part2/p3_steps/s6_isolate/logical | script=caddy-runs/s6_isolate-p16-t1.25-l3-bu/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=If the instruction will not use the multipliers, do not let the operands in
---
@code processing_element.sv "assign do_mul = " .. "is_pass <="
@mark "do_mul"
The memories put some word on `matrix_input` and `vector_input` in every cycle, also during a CLR, an OUT or a NOP. In those cycles the multipliers work out a product nobody uses.

**Operand isolation**: if the instruction will not use the multipliers, load zeros into `m_q` and `v_q` instead. A multiplier whose inputs hold still does not switch.

`do_mul` is 1 when the instruction arriving with the operands is a MAC or a PASS, the only two that use a product. `do_mul ? matrix_input : '0` is 32 AND gates. So the hardware added is 64 AND gates and a few gates of decode per PE.
---
@code processing_element.sv "c_mode  <= (pe_inst_valid" +3
@mark "c_mode" "c_shift"
Is it still correct? Zeros replace the operands only when the instruction is not MAC or PASS, and only MAC and PASS ever read the product. Nothing that is used has changed. All tests pass.

The same idea at the other end, highlighted: `c_mode` stays 0 unless the instruction looks at the mode, and `c_shift` stays 0 unless it is a RND. The adder, the rounder and the clamp then see inputs that change less often.
---
@report pe/s6_isolate-l3-t1.2/reports/power_report "Power Group" .. "Total  "
@mark "combinational"
@score pe/s6_isolate-l3-t1.2
**Run 11** (`pe/s6_isolate-l3-t1.2`): one PE alone, 1.2 ns, timing met with 0.0002 to spare.

    switching, one PE, 1.2 ns, before (pe/s5_local-l3-t1.2):   3.641 mW
    switching, one PE, 1.2 ns, after:                          0.245 mW

The `combinational` row fell from 3.31 mW to 0.208 mW. (The experiments log and the Part 3 report quote "4.48 → 0.245". The 4.48 is the before-PE at 1.0 ns. At the same 1.2 ns the before is 3.64.)
---
@report pe/s6_isolate-l3-t1.2/reports/power_report "Design has unannotated primary inputs"
A fifteen-fold drop from 64 AND gates deserves suspicion. The top of the power report explains it:

`Warning: Design has unannotated primary inputs. (PWR-414)`

"Unannotated" means nobody told the tool how the inputs behave. Nobody gave it your test programs. So it assumes every input bit is random. For the nine bits of `opd_inst` to say MAC or PASS, the two opcode bits must be 00 (1 chance in 4) and the five value bits must be 0 or 3 (2 chances in 32). That is 1 instruction in 64. To the tool, an isolated multiplier sits still 63 cycles out of 64.

In the real tests it is the other way round: a tile of the INT8 test is 1,024 MACs in 1,027 instructions. **Be honest about this in the oral**: the FoM is defined by this report, so the saving counts, but on the real programs it would be small.
---
@report s6_isolate-p16-t1.25-l3-bu/results.txt "1.25" +7
@score s6_isolate-p16-t1.25-l3-bu
**Run 12** (`s6_isolate-p16-t1.25-l3-bu`): the whole chip, bottom-up, 1.25 ns.

    slack   +0.0112                    met
    area    201,131 µm²
    power   23.43 + 4.24 = 27.66 mW
    FoM     168

Run 13 is the same with 64 PEs: a quarter of the cycles (4,118 + 2,070 + 1,046 = 7,234), four times the area (800,030 µm², under the 1,000,000 limit), FoM 112.
---
@report s6_isolate-p16-t1.25-l3-bu/reports/power_report_hier "g_pe[0].u_pe (processing_element_LAT3)"
@report s6_isolate-p16-t1.25-l3-bu/reports/power_report_hier "Hierarchy  " 
@mark "g_pe[0].u_pe" "1.44e+03"
But one number does not add up. One PE alone: 0.245 mW of switching. Sixteen of them: about 3.9 mW. The chip reports **23.43 mW**.

`power_report_hier` splits power by instance, with the same names as the timing report. The row for `g_pe[0].u_pe`, first number (switching, in µW): `1.44e+03`. That is 1.44 mW **per PE**, six times what the PE measured alone.

Same netlist, frozen. The only thing that differs is what the PE is fed. Something in the chip keeps the multipliers busy. Hold that thought through a short detour: three things that were tried at this point and dropped.

=== v7 | Code version 6 (dropped) · Isolating the accumulator too (s7_isoacc) | rtl=part2/p3_steps/s7_isoacc/logical | script=caddy-runs/s6_isolate-p16-t1.25-l3-bu/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=Three experiments that said no. A result that says no is still a result
---
@code processing_element.sv "logic [`PE_ACCUMULATION_BITWIDTH-1:0] acc_r, acc_o;" +2
@mark "acc_r" "acc_o"
If hiding operands from the multipliers works, hide `acc` from the rounder and the clamp too: they only matter in RND and OUT cycles. `acc_r` and `acc_o` are `acc` in those cycles and zeros otherwise, so a MAC changing `acc` would not make the rounder and the clamp switch.
---
@report pe/s7_isoacc-l3-t1.2/results.txt "slack"
@score pe/s7_isoacc-l3-t1.2
**Run 14** (`pe/s7_isoacc-l3-t1.2`): one PE alone at 1.2 ns. Switching power did fall, 0.245 → 0.172 mW. But timing **fails by 0.3061 ns**, where the version before met it.
---
@report pe/s7_isoacc-l3-t1.2/compile.log "Lower bound estimate"
@code processing_element.sv "acc_next = round_lanes(acc_r"
@mark "acc_r"
The log: the estimate the tool prints after retiming rose to 1.79, from 1.49 for the version before. Our reading, which these reports do not confirm: the new gates sit in the loop from `acc` through the rounder back to `acc`. A loop is the one place where retiming cannot help, since it cannot add a register to a loop without changing what the circuit computes. What is measured is the estimate and the slack.

A small power gain for a large loss of clock period, and time has the exponent. **Dropped.**
---
@report pe/s6_isolate-l4-t1.0/results.txt "slack"
@score pe/s6_isolate-l4-t1.0
Second experiment, on version 5: a **4-stage** pipeline (`LAT` = 4), one more row for the multiplier to be spread over, at the cost of one more cycle per test.

Runs 15 and 18: at a 1.0 ns target the PE misses by 0.1836 (so it reaches 1.18), at 0.9 by 0.2549 (1.15). The 3-stage PE of version 4 also reached about 1.15 (run 10). **No faster.** So one more row for the multiplier does not buy a shorter clock. Our guess at what limits it, not shown by these reports (their worst paths run between flip-flops): the PE's input paths, which only get the last quarter of the period and have the `do_mul` decode in them. Dropped.
---
@report pe/s6_isolate-l3-t1.2-gate/results.txt "slack"
@score pe/s6_isolate-l3-t1.2-gate
Third experiment: **automatic clock gating**. One option makes the tool add cells that stop the clock to flip-flops in cycles where they would only reload their old value.

Run 16, one PE: area 6% smaller, counted power about the same (0.240 + 0.257 mW), and timing misses by 0.0246. Nothing gained where it counts. Not used. (It comes back once more, on the final design, with a worse result.)

Now back to the number that did not add up.

=== v8 | Code version 7 · The valid bit (s8_valid) | rtl=part2/p3_steps/s8_valid/logical | script=caddy-runs/s8_valid-p16-t1.24-l3-bu/dc_synth.tcl | defines=caddy-runs/s1_base-p16-t1.5/defines.sv | sub=One wire and one AND. The chip's switching power falls from 23.4 to 2 mW
---
@code processing_element.sv "assign do_mul = opd_valid" +1
@mark "do_mul" "opd_valid"
The accumulator experiment is gone again (red lines), and one condition is new (green): `opd_valid`. This is the whole of the last step. First, why.

The puzzle: a PE alone switches 0.245 mW, the same PE in the chip 1.44 mW. In the chip, the PE's instruction inputs are not random bits. They come from the controller. So what does the controller send when the tool's random simulation runs?
---
@code defines.sv "`define PE_MAC_OPCODE 2'd0" +1
@code defines.sv "`define MODE_INT8 2'd0"
@mark "2'd0" "5'd0"
Fact one, from `defines.sv` (the last tab but one): the opcode of MAC is 0, its value field is 0, and mode 0 is INT8. So **nine zero bits are a valid instruction: MAC INT8**.
---
@code controller.sv "if (!rst_n) begin" #2 +3
@code controller.sv "assign opd_inst      = pe_pipe[PW*0 +: PW];"
@mark "pe_pipe" "opd_inst" "'0"
Fact two: when the controller is in reset, its row of instruction registers holds zeros (`pe_pipe <= '0`), and so does `cur`, the register that feeds the row. Until a first instruction is loaded, zeros keep flowing in. Stage 0 of that row is `opd_inst`.

Put the two together. A controller that is in reset, or has nothing loaded yet, sends the PEs nine zeros. Nine zeros say MAC. So `do_mul` is 1, the operand registers load whatever the memories are driving, and all sixteen PEs keep multiplying for a controller that is doing nothing.
---
@report final-p16-t1.24/reports/power_nets "opd_valid   "
@report final-p16-t1.24/reports/power_nets "Design has unannotated primary inputs"
@mark "opd_valid" "0.424"
And how often does the tool think that happens? For power it treats every input of the chip as random, and one of those inputs is `rst_n`. So in the tool's picture the chip is in reset part of the time. (That is our explanation. No report lists `rst_n` itself.)

What a report does show is what the tool believes about the result. This file (from the final run) lists nets with their **static probability**, the fraction of time the net is 1. For `opd_valid`, "a real instruction is being issued": `0.424`. The tool thinks a real instruction is there 42% of the time. In the real tests it is nearly 100%.
---
@code controller.sv "assign opd_valid     = pe_vld_pipe[0];"
@code controller.sv "output logic         opd_valid"
@mark "opd_valid" "pe_vld_pipe"
The fix. The controller already knows whether stage 0 holds a real instruction: `pe_vld_pipe[0]`, one bit, reset to 0. Send it out as a new output, `opd_valid`.
---
@code top.sv ".opd_valid(opd_valid)" #2
@code top.sv "logic                      opd_valid;"
@mark "opd_valid"
`top.sv`: one wire, connected to the controller and to every PE.
---
@code processing_element.sv "assign do_mul = opd_valid" +1
@code processing_element.sv "input logic         opd_valid,"
@mark "opd_valid"
And the PE requires it: `do_mul` = `opd_valid` AND (MAC or PASS). One wire from the controller to the PEs and one `&&`.

Would anything break without it? Nothing the tests check. Version 5 passed every test. `do_mul` only decides whether the operand registers load real words or zeros, and whether a product is *used* is decided later by `c_mac` and `c_pass`.
---
@report s8_valid-p16-t1.24-l3-bu/results.txt "1.24" +7
@score s8_valid-p16-t1.24-l3-bu
**Run 19** (`s8_valid-p16-t1.24-l3-bu`): the whole chip, bottom-up, 1.24 ns.

    slack   +0.0099                    met
    area    200,595 µm²
    power   1.98 + 4.31 = 6.29 mW      (switching was 23.43)
    FoM     37.5

The first result under 100.
---
@report s8_valid-p16-t1.24-l3-bu/reports/power_report_hier "g_pe[0].u_pe (processing_element_LAT3)"
@mark "g_pe[0].u_pe" "102.994"
The same row of `power_report_hier` as before: `g_pe[0].u_pe` now has 102.994 µW of switching power. That is **0.10 mW per PE, down from 1.44**.

Leakage (4.31 mW), the power a cell uses just by being switched on, is now two thirds of the counted power. No RTL change touches it: it depends only on how many cells there are and how big.

The same honesty as before applies, more strongly. In the real tests the controller is almost never idle, so this saving exists because of how the report models the inputs. What the step fixed is still a real flaw: a chip that multiplies garbage while held in reset wastes power.
---
@report s8_valid-p64-t1.24-l3-bu/results.txt "1.24" +7
@score s8_valid-p64-t1.24-l3-bu
**Run 21**: the same design with **64 PEs**. Cycles fall to 7,234, a quarter, and a quarter to the power 2.3 is 0.04. Area (798,373 µm²) and power (27.36 mW) are each about four times larger. FoM **27.0**.

Better than 37.5. Not submitted: full credit was already reached at 16 PEs, the area is four fifths of the 1,000,000 µm² limit, and the staff's default setup builds 16 PEs. It is in the report as the sizing experiment.
---
@report s8_valid-p16-t1.26-l3-bu-gate/results.txt "1.26" +7
@score s8_valid-p16-t1.26-l3-bu-gate
**Run 23**: clock gating once more, on this design. FoM **65** at 1.26 ns. Counted switching power went *up*, from 1.98 to 6.87 mW.

We did not find out why. Say exactly that if asked. Rejected.
---
@chart s1_base-p16-t1.5="v0: Part 2 RTL, 1.5 ns" s4_mult-p16-t2.2-l2-bu="v3: 4 multipliers, 2.2 ns" s5_local-p16-t1.3-l3-bu="v4: local decode, 1.3 ns" s6_isolate-p16-t1.25-l3-bu="v5: isolation, 1.25 ns" s8_valid-p16-t1.24-l3-bu="v7: valid bit, 1.24 ns"
@score s8_valid-p16-t1.24-l3-bu
With the bottom-up flow, the earlier versions could also be given a **valid** number each (runs 22 and 24), so every bar here met timing:

Version 3 needs 2.2 ns and scores 710, worse than the baseline: the period went from 1.5 to 2.2 ns and (2.2 / 1.5)^2.3 = 2.4, even though power nearly halved. That 710 is the honest price of timing the multiplier. Everything after it is real gain.

=== v9 | Final · The submission runs | rtl=part2/optimized_verilog/logical | script=part2/optimized_verilog/synth/dc_synth.tcl | defines=caddy-runs/final-p16-t1.24/defines.sv | sub=part2/optimized_verilog: the same RTL as version 7, run fresh. The number to quote: 40.2
---
@code processing_element.sv "assign do_mul = opd_valid" +1
The final design in `part2/optimized_verilog/` is version 7, file for file, with the bottom-up script as its `dc_synth.tcl`. No RTL changes on this page.

What is left is to produce the number the graders would get: a fresh, standalone `make synthesize` of exactly the submitted folder. That took four tries (rows 25 to 28), and each taught something.
---
**Row 25** has no folder: the first attempt ran on a copy on the cluster that had not been updated, so it synthesized older RTL with the flat script (slack −0.38). Discarded. The lesson is in the queue script now: it prints which RTL and which script a job uses, and moves stale results aside.
---
@report final-p16-t1.26/results.txt "slack"
@score final-p16-t1.26
**Row 26** (`final-p16-t1.26`): a slightly *looser* clock, 1.26 ns, to be safe. It **fails**, by 0.0183.

A longer period missed timing where a shorter one had met it. How?
---
@report final-p16-t1.26/reports/pe_alone_timing "slack (VIOLATED)"
@code dc_synth.tcl "set PE_PERIOD [expr $CLK_PERIOD - $PE_GUARD]"
@mark "PE_PERIOD" "PE_GUARD"
`reports/pe_alone_timing` is stage 1's own timing report. At 1.26 ns, stage 1 aimed the PE at 1.26 − 0.03 = 1.23 ns, and the tool stopped 0.0483 short of that. The 0.03 guard could absorb only part of it: −0.0483 + 0.03 = −0.0183.

The tool **searches** for a good netlist. It does not find the best one, and a slightly different target sends the search somewhere else. "It met at 1.24" does not prove it meets at 1.26. Every period has to be run.
---
@report final-p16-t1.24/results.txt "1.24" +7
@score final-p16-t1.24
**Row 27** (`final-p16-t1.24`): **the submission run.** Error flag 0, slack +0.0301.

    cycles  16,442 + 8,250 + 4,154        = 28,846
    time    28,846 × 1.24 ns              = 35,769 ns
    power   2.41 + 4.30 mW                = 6.71 mW
    FoM     35,769^2.3 × 201,734 × 6.71 × 10^-15
          = 2.972e10 × 201,734 × 6.71 × 10^-15 = 40.2
---
@report final-p16-t1.24/reports/timing_report_maxsm "Startpoint:" +3
@mark "g_pe[0].u_pe" "DP_OP_1032_125_9252"
Read the final critical path with everything you now know.

`g_pe[0].u_pe/DP_OP_1032_125_9252/clk_r_REG116_S6`: inside PE 0, inside `DP_OP_...`, which is a name the tool gives to a block of arithmetic it built (like `mult_x_7` earlier), and a retimed flip-flop. The slowest path of the whole chip is inside the PE's arithmetic.
---
@report final-p16-t1.24/reports/timing_report_maxsm "U3633/ZN (AOI21_X1)" .. "slack (MET)"
@code processing_element.sv "always_ff @(posedge clk, negedge rst_n) begin" #2 +8
@mark "DFFR_X1" "MUX2_X1" "negedge rst_n"
Of its 25 cells, 14 are `AOI21` or `OAI21`, in alternating runs: a carry chain. It ends in a `MUX2_X1` in front of a `DFFR_X1`, a flip-flop with a reset. In the final PE the flip-flops with a reset are `acc` and `out` (highlighted) and the action flags with the mode and shift registers. An adder's carry, then a choice, then a reset flip-flop: that fits the accumulate, `acc` + product chosen by the `always_comb` into `acc`. The names cannot confirm it beyond that.

Arrival 1.1683, required 1.24 − 0.0416 (setup) = 1.1984, slack 0.0301.
---
@report final-p16-t1.24/reports/area_report_hier "g_pe[0].u_pe" 
@report final-p16-t1.24/reports/area_report_hier "top     "
@mark "12523.2800" "g_pe[0].u_pe"
`area_report_hier`, by instance again: every PE is 12,523.28 µm², identical to the last digit, because all sixteen are the one frozen netlist. 16 × 12,523 = 200,372 of the chip's 201,734 µm²: **99.3% of the area is PEs.** Controller, buffer and instruction memory logic together are the `top` row's own two columns, 436 + 926 = 1,362 µm².
---
@report s8_valid-p16-t1.24-l3-bu/reports/pe_alone_timing "slack"
@score s8_valid-p16-t1.24-l3-bu
Why 40.2 and not the 37.5 from version 7? Same RTL, same script, same period. That earlier run was made inside a tool session shared with other jobs. Its stage 1 built a PE that missed its own target by 0.0101 (this line) and still fit in the chip (+0.0099). The fresh run built a slightly different PE that met its target by 0.0001.

So the tool did not give the same netlist twice. We do not know exactly why (the shared session is the one difference we know of). **Quote 40.2**: it is what the submitted files reproduce with one command.
---
@report final-p16-t1.25-g0.04/results.txt "1.25" +7
@score final-p16-t1.25-g0.04
**Row 28**: one more try for a better number: 1.25 ns with a wider guard (0.04, so the PE has the same 1.21 ns target). Valid, FoM **44.7**. Worse than 40.2: the same PE stage, but the top stage came out with more switching power at the looser clock. Not used.
---
@chart base-p16-t2.0="Part 2 design, 2.0 ns" s1_base-p16-t1.5="v0: same RTL, 1.5 ns" s4_mult-p16-t2.2-l2-bu="v1-3: pipeline, shared, 2.2 ns" s5_local-p16-t1.3-l3-bu="v4: local decode, 1.3 ns" s6_isolate-p16-t1.25-l3-bu="v5: isolation, 1.25 ns" final-p16-t1.24="v7 final, 1.24 ns"
@score final-p16-t1.24
The whole story:

- **708 → 517**: shorter clock, same RTL. But the multiplier was never timed.
- **517 → 710**: registers around the multiplier, one rounder, four multipliers. Worse, because now it is timed.
- **710 → 316**: decode inside the PE, three stages, bottom-up synthesis. The period falls from 2.2 to 1.3 ns.
- **316 → 168**: operand isolation. Large under the report's random inputs, small on real programs.
- **168 → 40.2**: the valid bit. A controller in reset, or with nothing loaded, no longer looks like a stream of MACs.

517 → 40.2 is **92% better** than the baseline. 708 → 40.2 is 94% better than the Part 2 design as submitted.
---
@report final-p16-t1.24/reports/timing_report_maxsm "Startpoint:" +3
The method, in one place, for the oral:

- **Hierarchy prefix** tells you the file: `g_pe[i].u_pe/` is `processing_element.sv`; no prefix is `top` (controller, buffer), unless the log says the PEs were ungrouped.
- **Cell types** tell you the logic: `FA`/`HA` stacks are multipliers, `AOI21`/`OAI21` alternating is a carry chain, `DFFR` has a reset and `DFF` does not.
- **A line with your module name in brackets** is a port: the path crosses a module wall there.
- **`_reg` names** in `compile.log` are your registers. `clk_r_REG` names are retimed ones.
- **"will be removed"** in `compile.log`: ask who reads that register.
- **Instance rows** in the `_hier` reports use the same names as the paths.

The reports panel below is a full browser: click any run and any file.

=== v10 | Walkthrough · One MAC through the final chip | rtl=part2/optimized_verilog/logical | script=part2/optimized_verilog/synth/dc_synth.tcl | defines=caddy-runs/final-p16-t1.24/defines.sv | sub=part2/optimized_verilog/logical, the files you share in the oral: one MAC, cycle by cycle
---
@code top.sv "localparam int LAT = 3"
@mark "LAT"
This page follows **one MAC** through the files you submitted, `part2/optimized_verilog/logical/`. Call the cycle in which the controller starts the instruction cycle **t**. The product lands in `acc` at the end of cycle **t+4**.

`LAT = 3` is set once, here, and passed to the controller, the buffer and every PE. It is the number of cycles from "operands arrive at the PE" (t+1) to "accumulator updated" (t+4).

    t     controller holds it in cur; buffer sends the addresses     controller.sv, buffer.sv
    t+1   memory words arrive; PE registers its operands             buffer.sv, processing_element.sv
    t+2   multiply, first half (retiming splits it over two cycles)  processing_element.sv
    t+3   multiply, second half; PE decodes what it will do          processing_element.sv
    t+4   acc = acc + product                                         processing_element.sv
---
@code controller.sv "end else if (inst_exec_begins) begin" +9
@mark "cur" "inst_exec_begins" "last_rep"
**Cycle t, the controller.** When an instruction begins, `cur` loads it from the instruction memory. Then each cycle is one repetition: the two memory offsets step by their increments and `count` counts down. The repetition with count 0 is the last one (`last_rep`).
---
@code controller.sv "assign last_rep" +1
@mark "inst_exec_begins" "last_rep"
`inst_exec_begins` is true when idle *or on the last repetition*, so the next instruction loads on the same edge the last one finishes: **no gap cycle** between instructions. The same signal tells the instruction memory to step its program counter (`advance_pointer` in `top.sv`).
---
@code controller.sv "= cur.buf_instruction" +1
@mark "buf_inst" "buf_inst_valid"
Still cycle t. The buffer's half of the instruction goes out **straight from `cur`**, no delay. The memories have to be asked first, because they answer one cycle later.
---
@code buffer.sv ") u_matrix_mem (" +8
@mark "mema_offset" "matrix_data" "u_matrix_mem"
**Cycle t, MEM0 (the matrix).** Its address is the controller's `mema_offset`, directly. The 512-bit word comes out on `matrix_data` in cycle **t+1**: 16 slices of 32 bits, one per PE.
---
@code buffer.sv "case (buf_inst.mode)" +4
@mark "mem1_addr" "memb_offset"
**Cycle t, MEM1 (the vector).** `memb_offset` counts *elements*, but MEM1 holds 32-bit *words*. In INT8 four elements share a word, so the word number is the element number divided by 4, rounded down: drop the low 2 bits (`[15:2]`). INT16: two per word, drop 1 bit. INT32: one per word.

    INT8 element 6  ->  word 6 / 4 = 1 (rounded down),  byte 6 - 4 = 2 of that word
---
@code buffer.sv "case (mode_q)" +10
@mark "memb_q" "mode_q" "vector_data" "mem1_word"
**Cycle t+1, the vector word arrives.** The low bits that were dropped now pick the element out of the word. They are *last* cycle's bits (`memb_q`, `mode_q`, registered at the top of this file), because the word that arrives answers last cycle's address.

`{4{...}}` copies that one element into every lane, so every lane of every PE multiplies by the same vector element.
---
@code top.sv "begin : g_pe" +12
@mark "vector_data" "matrix_data" "output_data"
**Cycle t+1, into the 16 PEs.** Every PE gets the same `vector_data` (a broadcast) and the same instruction (SIMD). Each gets its own 32-bit slice of `matrix_data`, PE 0 the leftmost, and drives its own slice of `output_data`.

No wire goes from one PE to another. That is why this is a **SIMD array, not a systolic array**: a systolic array (the TPU in the accelerators lecture) passes data from neighbour to neighbour every cycle, and is weight stationary.
---
@code controller.sv "always_ff @(posedge clk, negedge rst_n) begin" #2 +13
@mark "opd_inst" "pe_inst" "pe_pipe"
**The PE half of the instruction** travels down a row of registers, `pe_pipe`, one stage per cycle:

    stage 0 = cycle t+1   opd_inst   same cycle as the memory words: the PE registers its operands
    stage 2 = cycle t+3   pe_inst    one cycle before the PE acts: the PE registers a decoded copy
    stage 3 = cycle t+4              the PE acts (MAC, OUT, RND, ...)
---
@code processing_element.sv "assign do_mul = opd_valid" +9
@mark "do_mul" "m_q" "v_q" "opd_valid"
**Cycle t+1, in the PE.** At the end of t+1 the PE registers both operands into `m_q` and `v_q`. **Operand isolation:** unless this is a valid MAC or PASS, they load zeros instead, so the multipliers see no change and burn no switching power.

`opd_valid` is in the condition because an idle controller sends all zeros, and all zeros is the MAC encoding. Adding it was the last step of Part 3 (168 -> 40.2).
---
@code processing_element.sv "assign p0 = a0 * b0;" +6
@mark "p0" "p1" "p2" "p3" "prod"
**Cycles t+2 and t+3, the multiply.** Four multipliers serve every mode (the table just above these lines): INT32 uses p0 for its one lane, INT16 uses p0 and p1, INT8 uses all four. `prod` packs the lane products side by side.

    MACs per cycle    INT32  1 per PE x 16 = 16
                      INT16  2 per PE x 16 = 32
                      INT8   4 per PE x 16 = 64
---
@code processing_element.sv "always_ff @(posedge clk) prod_pipe <= {prod_pipe" +4
@mark "prod_pipe" "prod_q"
In the RTL the whole multiply happens in cycle t+2 and lands in two rows of product registers (`prod_pipe`). Synthesis **retimes** them: it moves registers back into the multiplier, so the multiply is spread over t+2 and t+3. Moved registers are why the reports say `clk_r_REG` instead of `prod_pipe_reg`.

`prod_q`, the last row, holds the product during cycle t+4. Note these registers have **no reset** (`@(posedge clk)` only).
---
@code processing_element.sv "c_rnd   <= pe_inst_valid" +4
@mark "c_mac" "pe_inst"
**Cycle t+3, decode.** `pe_inst` (stage 2) arrives, and at the end of t+3 the PE registers one flag per action: `c_rnd`, `c_mac`, `c_out`, `c_pass`, `c_clr`. So in cycle t+4 the PE acts from its own local registers, and no path runs from the controller through the PE's arithmetic in one cycle. That path was the critical path of step 2.
---
@code processing_element.sv "end else if (c_mac) begin" +1
@code processing_element.sv "acc <= acc_next;"
@mark "acc_next" "prod_q" "add_lanes"
**Cycle t+4, the MAC lands.** `acc_next = add_lanes(acc, prod_q, ...)`: one 67-bit adder adds every lane at once, with a spare bit between lanes that lets a carry cross (INT32) or stops it (INT8, INT16). At the end of t+4, `acc` takes the new sum.

`acc` never leaves the PE while a sum is being built, while both inputs stream in: that is **output stationary**.
---
@report final-p16-t1.24/reports/timing_report_maxsm "Startpoint:" +3
@code processing_element.sv "always_comb begin" +6
@mark "acc_next" "DFFS_X1" "DFFR_X1"
**The critical path is (most likely) this loop**: `acc` -> the lane adder -> the `always_comb` choice -> `acc`.

Both ends are flip-flops with a set or reset (`DFFS_X1`, `DFFR_X1`). In the PE only `acc`, `out` and the decode registers have a reset; the product rows do not. Between them: 14 `AOI21`/`OAI21` cells in alternating runs (a carry chain, the adder) and a `MUX2_X1` (the choice). The names alone cannot prove more than that.

    arrival 1.1683    required 1.24 - 0.0416 (setup) = 1.1984    slack +0.0301 (MET)
---
@code processing_element.sv "end else if (c_out) begin" +11
@mark "c_out" "out_next"
**Later, OUT.** After the last MAC of a sum, OUT clamps each `acc` lane into an output lane and puts it in `out`, which drives `vector_output`.

    INT8 lane: acc lane is 16 bits;  above 127 -> 127 (8'h7f),  below -128 -> -128 (8'h80)
---
@code buffer.sv "wr_pipe      <= {wr_pipe" +6
@mark "wr_pipe" "wr_pending" "wr_addr"
**WRITE.** The buffer's WRITE leaves the controller at once, like a read, but the PE results it stores reach `output_data` later. So the WRITE bit and its address wait in a row of registers, `wr_pipe`, for 1 + LAT = 4 cycles, and come out as `wr_pending` and `wr_addr`.
---
@code buffer.sv "assign write_control_n" +14
@mark "write_control_n" "output_data" "wr_addr" "u_output_mem"
**MEM2 (the output).** Write enable (`gwen`, active low) is `~wr_pending`, the address is the delayed `wr_addr`, and the data is `output_data`: all 16 PEs' `out` side by side, 512 bits.
---
@code top.sv "controller #(.LAT(LAT)) u_controller ("
@mark "u_controller" "u_buffer" "u_pe"
**The whole path in one breath, for the oral:**

- `u_controller` holds the instruction in `cur` and steps the offsets each repetition; the buffer half goes out at once, the PE half down `pe_pipe`.
- `u_buffer` reads MEM0 (`u_matrix_mem`, 512 bits, a slice per PE) and MEM1 (`u_vector_mem`, one element, copied to every lane and every PE).
- `g_pe[i].u_pe` registers the operands (zeros unless MAC/PASS), multiplies over two cycles with four shared multipliers, and adds into `acc` at t+4.
- OUT clamps `acc` into `out`; WRITE waits 4 cycles in `wr_pipe`, then writes all 16 outputs to MEM2 (`u_output_mem`).
- Memory = `u_buffer`. Datapath = the 16 `u_pe`. Control = `u_controller` + `u_instruction_memory`.
