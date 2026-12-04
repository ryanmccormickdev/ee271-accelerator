# Lecture 05 · The whole chip, cycle by cycle

> **Level:** all four boxes at once
> **You arrive with:** the buffer (lecture 03) · the controller and the instruction memory (lecture 04) · delay registers (lecture 02) · the block diagram (lecture 01)
> **You leave with:** `generate`, `genvar`, a `for` that makes copies, `x[start +: width]`, fan-out, pipeline · every line of `top.sv` · what every wire carries in each of the run's 20 cycles · where the fixed 8 cycles go · the cycle count as a formula in the number of PEs

## The problem

You can now read three of the four boxes on their own. Two things are left
before the datapath.

First, something has to wire the boxes together, and make sixteen copies of
the PE without sixteen hand-written instances. That is `top.sv`, the last
file you wrote for Part 2 that isn't the PE.

Second, knowing each box alone is not the same as seeing the chip run. This
lecture puts the recorded run in one table, every cycle from reset to done,
so that you can point at any cycle and say what each box is doing and why.

## 1. `top.sv` is the block diagram

Open `top.sv` next to lecture 01's drawing of the chip, repeated here:

![The chip as four boxes; each bus has a slash with its width, and the four one-bit wires have none. instruction_memory outputs inst (63 bits) and inst_valid to the controller, and receives advance_pointer from the controller's inst_exec_begins. The controller outputs pe_inst (9 bits) and pe_inst_valid to the processing elements, and buf_inst (36 bits) and buf_inst_valid to the buffer. The buffer outputs matrix_data (512 bits) to the PEs' matrix_input and vector_data (32 bits) to the PEs' vector_input. The 16 processing elements' vector_output, side by side, returns as the 512-bit output_data into the buffer. Labels: instruction_memory and controller are control, the buffer is memory, the processing elements are datapath.](fig/01/chip.svg)

Lines 3 to 11 are the port list: `clk`, `rst_n`, and the 7-bit `instruction_count`. Lines 13 to 57
are the drawing, as text:

```systemverilog
    // Top Level Signals
    instruction_t inst;
    wire          inst_valid;
    wire          inst_exec_begins;

    instruction_memory u_instruction_memory (
        .clk(clk),
        .rst_n(rst_n),
        .inst(inst),
        .inst_valid(inst_valid),
        .advance_pointer(inst_exec_begins),
        .instruction_count(instruction_count)
    );

    // START IMPLEMENTATION

    pe_inst_t                  pe_inst;
    logic                      pe_inst_valid;
    buf_inst_t                 buf_inst;
    logic                      buf_inst_valid;
    logic [`MEM0_BITWIDTH-1:0] matrix_data;
    logic [`MEM1_BITWIDTH-1:0] vector_data;
    logic [`MEM2_BITWIDTH-1:0] output_data;

    controller u_controller (
        .clk(clk),
        .rst_n(rst_n),
        .inst(inst),
        .inst_valid(inst_valid),
        .inst_exec_begins(inst_exec_begins),
        .pe_inst(pe_inst),
        .pe_inst_valid(pe_inst_valid),
        .buf_inst(buf_inst),
        .buf_inst_valid(buf_inst_valid)
    );

    buffer u_buffer (
        .clk(clk),
        .rst_n(rst_n),
        .buf_inst(buf_inst),
        .buf_inst_valid(buf_inst_valid),
        .matrix_data(matrix_data),
        .vector_data(vector_data),
        .output_data(output_data)
    );
```

There is no logic here at all: no `assign`, no `always`. The file declares
ten named wires and plugs them into three instances.

- The ten declarations are the ten wires of the drawing: `inst`, `inst_valid`,
  `inst_exec_begins`, then `pe_inst`, `pe_inst_valid`, `buf_inst`,
  `buf_inst_valid`, `matrix_data`, `vector_data`, `output_data`. Their types
  give the widths: 63, 1, 1, 9, 1, 36, 1, 512, 32, 512. (Those are for 16 PEs.
  In the recorded run, with 2 PEs, the two 512s are 64.)
- A wire connects two boxes when the same name appears in two instances: on
  an output port of one and an input port of the other.
  `buf_inst` is in `u_controller` and in `u_buffer`: that is the wire from the
  controller to the buffer.
- One line has different names on its two sides:
  `.advance_pointer(inst_exec_begins)`. The instruction memory's port
  `advance_pointer` is connected to the wire `inst_exec_begins`, which the
  controller drives. It is the one wire in the drawing whose two ends have
  different names.

The staff wrote the first block, down to the instruction memory. Everything
after `// START IMPLEMENTATION` is yours.

## 2. Sixteen copies: `generate`

The fourth box is sixteen PEs. Writing sixteen instances by hand would work,
but the number of PEs is a macro, `` `PE_COUNT ``, and the code has to follow
it. Lines 59 to 73:

```systemverilog
    // PE i gets the i-th 32-bit slice (from the left) of matrix_data and drives the same slice of output_data.
    genvar i;
    generate
        for (i = 0; i < `PE_COUNT; i++) begin : g_pe
            processing_element u_pe (
                .clk(clk),
                .rst_n(rst_n),
                .pe_inst(pe_inst),
                .pe_inst_valid(pe_inst_valid),
                .vector_input(vector_data),
                .matrix_input(matrix_data[`PE_INPUT_BITWIDTH*(`PE_COUNT-1-i) +: `PE_INPUT_BITWIDTH]),
                .vector_output(output_data[`PE_OUTPUT_BITWIDTH*(`PE_COUNT-1-i) +: `PE_OUTPUT_BITWIDTH])
            );
        end
    endgenerate
```

New syntax, piece by piece:

- `generate` … `endgenerate` marks a region where the code *builds hardware
  by rule* instead of listing it.
- ``for (i = 0; i < `PE_COUNT; i++)`` is written like a C++ loop, and `i++`
  means "add 1 to `i`" as in C++. **But it is not a loop that runs while the
  chip runs.** It is an instruction to the synthesis tool: make one copy of
  the body for `i` = 0, another for `i` = 1, and so on up to 15. When the
  chip exists, all sixteen copies sit side by side and the `for` is gone.
- `genvar i;` declares `i` as that kind of counter. It is not a wire and not
  a register. It exists only while the design is being built.
- `begin : g_pe` gives the copies a name. The sixteen instances are called
  `g_pe[0].u_pe`, `g_pe[1].u_pe`, up to `g_pe[15].u_pe`. Those are the names
  you will see in the synthesis reports of lecture 07.

**The copy rule: a `for` inside `generate` is a stamp. The hardware is the
body, once per value of `i`.**

## 3. A slice by start and width: `+:`

Each copy must get its own 32 bits of the 512-bit `matrix_data`. You know
slices written with two ends, like `x[15:8]`. Here the ends depend on `i`,
and there is a form made for that:

```systemverilog
x[start +: width]     // width bits, beginning at bit number start and going up
```

So `x[8 +: 4]` is the same as `x[11:8]`: four bits starting at bit 8. The
width has to be a fixed number, which is what lets the tool know how many
wires the slice is; the start can be computed.

In your code the width is `` `PE_INPUT_BITWIDTH ``, which is 32, and the start
is 32 × (`` `PE_COUNT `` − 1 − `i`). With 16 PEs:

| `i` | start = 32 × (15 − `i`) | the slice | which is |
|---|---|---|---|
| 0 | 480 | `matrix_data[511:480]` | the leftmost 32 bits |
| 1 | 448 | `matrix_data[479:448]` | the next 32 |
| 15 | 0 | `matrix_data[31:0]` | the rightmost 32 bits |

![The 512-bit bus matrix_data drawn as a bar of 32-bit slices. From the left: PE 0 gets bits 511 to 480, PE 1 gets 479 to 448, PE 2 gets 447 to 416, and so on to PE 14 with bits 63 to 32 and PE 15 with bits 31 to 0. Note: start bit is 32 times 15 minus i, width is 32; the leftmost slice is PE 0.](fig/05/slices.svg)

The "`PE_COUNT` − 1 − `i`" is there so that PE 0 gets the **left** end. That
matches lecture 00: the leftmost lane of a MEM0 word is the tile's first row,
and PE 0 owns the first lanes.

The same slice of `output_data` is connected to the PE's `vector_output`. An
output connected to a slice means that PE drives those 32 wires of the bus,
and nobody else does. Sixteen PEs each drive their own 32, and together they
make all 512 bits. That is how the drawing's 512-bit `output_data`, the PEs'
outputs side by side, is built.

> **✏️ Sketch 1 ★ / ✍️ Write 1: the stamp.** Draw three PE boxes (0, 1 and
> 15) with their slices, and copy the `generate` block beside them. Arrows:
> the stack of boxes → the `for`; each `matrix_data` slice → the `+:` line.

In the drawing the macros `` `PE_INPUT_BITWIDTH `` and
`` `PE_OUTPUT_BITWIDTH `` are written as their value, 32.

![Left: three boxes, g_pe[0].u_pe, g_pe[1].u_pe and g_pe[15].u_pe, with thirteen more between. Each has inputs pe_inst of 9 bits, vector_input fed by the 32-bit vector_data, and matrix_input fed by its own slice of matrix_data: bits 511 to 480, 479 to 448, and 31 to 0. Each output vector_output drives the same slice of output_data. Right: the generate block. Tag 1: the for makes 16 copies named g_pe[0] to g_pe[15]. Tag 2: each copy gets its own 32-bit slice of matrix_data. Tag 3: every copy gets the same vector_data and the same pe_inst. Tag 4: each copy drives its own 32-bit slice of output_data.](fig/05/map-generate.svg)

Two things to notice, because Part 3 changes `` `PE_COUNT ``:

- **What is shared.** `pe_inst`, `pe_inst_valid` and `vector_data` go to every
  PE. One output driving many inputs is called **fan-out**. With 16 PEs each
  of those wires feeds 16 inputs; with 64 PEs, 64. A wire that feeds more
  inputs is slower to switch, and the synthesis tool adds extra gates along it
  so the signal still arrives in time.
- **What grows.** `matrix_data` and `output_data` are 32 bits per PE. The
  macros `` `MEM0_BITWIDTH `` and `` `MEM2_BITWIDTH `` follow `` `PE_COUNT ``:
  512 for 16 PEs, 2048 for 64.

That is every line of `top.sv`.

## 4. One instruction, three cycles

Here is the test program again, with the short names this lecture uses:

| short name | the instruction | runs |
|---|---|---|
| CLR | `NOP \| CLR INT16 \| 1 0 0` | once: every accumulator = 0 |
| MAC | `READ INT16 0 0 \| MAC INT16 \| 3 1 1` | three times: columns 0, 1, 2 |
| OUT | `NOP \| OUT INT16 \| 1 0 0` | once: accumulators to outputs |
| WRITE | `WRITE 0 \| NOP INT16 \| 1 0 0` | once: outputs to MEM2 address 0 |
| tile 1's CLR, MAC, OUT, WRITE | the same four, with `READ INT16 3 0` and `WRITE 1` | |

Before the full table, follow a single step through the chip: the MAC
instruction's 1st time, the first MAC of tile 0.

| cycle | where it is | what happens |
|---|---|---|
| 7 | the buffer | `buf_inst` carries `READ`, address 0, element 0. MEM0 and MEM1 see their addresses. |
| 8 | the PEs | `matrix_data` carries word 0 and `vector_data` carries v[0] = 2. `pe_inst` carries `MAC`. Each lane multiplies and adds. |
| 9 | the accumulators | The accumulator registers show the new sums: 2, 6, −4, 0. |

Three cycles, and two one-cycle delays make them. On the way from the buffer
to the PEs: the memories (lecture 03's read rule: a memory's word comes out
one cycle after its address goes in) and `pe_inst` (lecture 02's delay
register, which copies the PE half one cycle late). After the PEs' arithmetic: the accumulators, which are
registers. Lecture 06 shows their code; for now take it that an accumulator
shows a MAC's result one cycle after the MAC.

Now the important part. The chip does not wait three cycles between steps. In
cycle 8, while the PEs work on the first MAC, the buffer is already handling
the second `READ`. Here is tile 0 with one row per step:

| step | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|
| CLR: `NOP \| CLR` | buffer | PEs | result | | | | |
| MAC, 1st time: `READ 0 0 \| MAC` | | buffer | PEs | result | | | |
| MAC, 2nd time: `READ 1 1 \| MAC` | | | buffer | PEs | result | | |
| MAC, 3rd time: `READ 2 2 \| MAC` | | | | buffer | PEs | result | |
| OUT: `NOP \| OUT` | | | | | buffer | PEs | result |
| WRITE: `WRITE 0 \| NOP` | | | | | | buffer | PEs, and MEM2 is written |

Read a column: in cycle 9 the buffer is on the third `READ`, the PEs are on
the second MAC, and the first MAC's sum has just appeared. Three steps are in
flight at once, each in a different part of the chip.

This arrangement has a name. A **pipeline** is work split into stages with
registers between them, so that each stage can start on the next item while
the later stages finish the earlier ones. Your chip is a short pipeline: the
buffer stage, then the PE stage. (The table's third column, "result", is not
more work. It is the first cycle in which the register shows the answer.)
Each step takes more than one cycle to get through, but a new step starts
every cycle, so the chip still finishes one step per cycle.

Look at the last row too. WRITE's buffer half is in the buffer in cycle 11,
the same cycle OUT's PE half is in the PEs. The WRITE wants to store the
outputs, but OUT is only making them in that cycle. That is the collision
lecture 03's `wr_pending` register solves: it writes MEM2 one cycle later.

## 5. The whole run

Every cycle of the recorded run: 2 PEs, INT16, the 6 × 3 example. Lanes are
written left to right, lane 0 first. Blank means "not valid" or "not used
this cycle".

| cycle | `buf_inst` | `pe_inst` | `matrix_data` | `vector_data` | accumulators | `output_data` | what just happened |
|---|---|---|---|---|---|---|---|
| 0–4 | | | | | 0, 0, 0, 0 | 0, 0, 0, 0 | `rst_n` is 0: every register is held at its reset value |
| 5 | | | | | 0, 0, 0, 0 | 0, 0, 0, 0 | reset is over; CLR is waiting on `inst` |
| 6 | NOP | | | | 0, 0, 0, 0 | 0, 0, 0, 0 | the controller has taken CLR |
| 7 | READ 0, 0 | CLR | | | 0, 0, 0, 0 | 0, 0, 0, 0 | |
| 8 | READ 1, 1 | MAC | 1, 3, −2, 0 | 2 | 0, 0, 0, 0 | 0, 0, 0, 0 | first MAC is computed |
| 9 | READ 2, 2 | MAC | 2, 0, 1, −3 | −1 | 2, 6, −4, 0 | 0, 0, 0, 0 | |
| 10 | NOP | MAC | −1, 2, 4, 1 | 3 | 0, 6, −5, 3 | 0, 0, 0, 0 | |
| 11 | WRITE 0 | OUT | | | −3, 12, 7, 6 | 0, 0, 0, 0 | tile 0's sums are complete |
| 12 | NOP | NOP | | | −3, 12, 7, 6 | −3, 12, 7, 6 | `wr_pending` is 1: MEM2 address 0 is written at the end of this cycle |
| 13 | READ 3, 0 | CLR | | | −3, 12, 7, 6 | −3, 12, 7, 6 | tile 1 begins |
| 14 | READ 4, 1 | MAC | 2, −1, 0, 0 | 2 | 0, 0, 0, 0 | 0, 0, 0, 0 | |
| 15 | READ 5, 2 | MAC | 2, 4, 0, 0 | −1 | 4, −2, 0, 0 | 0, 0, 0, 0 | |
| 16 | NOP | MAC | 2, 0, 0, 0 | 3 | 2, −6, 0, 0 | 0, 0, 0, 0 | |
| 17 | WRITE 1 | OUT | | | 8, −6, 0, 0 | 0, 0, 0, 0 | tile 1's sums are complete |
| 18 | READ 0, 0 (one extra instruction, section 7) | NOP | | | 8, −6, 0, 0 | 8, −6, 0, 0 | `wr_pending` is 1: MEM2 address 1 is written at the end of this cycle |
| 19 | | (the extra instruction's PE half) | | | 8, −6, 0, 0 | 8, −6, 0, 0 | the controller is idle again |
| 20 | | | | | (leftovers) | 8, −6, 0, 0 | both valid wires are 0: the test declares the run finished |

`READ 1, 1` is short for "READ, address *a* = 1, element *b* = 1".

Things to check for yourself in the table:

- **The `pe_inst` column is the `buf_inst` column one row down**, with the
  operation each instruction pairs with it. That is the delay register that
  copies the PE half one cycle late (lecture 02).
- **`matrix_data` and `vector_data` appear one row below their `READ`.**
  That is the read rule (lecture 03): a word comes out one cycle after its
  address goes in.
- **The accumulators change one row below each `MAC`.** Rows 9, 10 and 11
  (2, 6, −4, 0, then 0, 6, −5, 3, then −3, 12, 7, 6) are the sums you worked
  out by hand in lecture 00. One row below a `CLR`
  they are 0.
- **`output_data` changes one row below `OUT`**, and that is the row where
  `wr_pending` is 1.
- **No row is wasted between instructions.** Cycle 13 starts tile 1 directly
  after cycle 12. That is `inst_exec_begins` (lecture 04): in the last cycle
  of each instruction it takes the next one at the same edge.

(`output_data` goes back to zeros in cycle 14, one row below tile 1's `CLR`.
Lecture 06 shows why.)

> **✏️ Sketch 2 ★: your own table.** Cover the `matrix_data`, `vector_data`
> and accumulator columns. Using only the first two columns, the memories and
> the "one row below" rules, fill them in for cycles 13 to 18. The memories:
> MEM0 addresses 3, 4 and 5 hold 2, −1, 0, 0, then 2, 4, 0, 0, then 2, 0, 0, 0;
> the vector is v[0] = 2, v[1] = −1, v[2] = 3.

## 6. Counting the cycles

Lecture 00 gave the formula **cycles = tiles × (columns + 3) + 8** and
promised an accounting. Here it is against the table.

Each tile uses columns + 3 cycles of `buf_inst`: one `NOP` (for the `CLR`),
one `READ` per column, one `NOP` (for the `OUT`), one `WRITE`. For the
example that is 6 per tile: cycles 6 to 11 and cycles 12 to 17. The fixed 8
are the rest:

| cycles | how many | why |
|---|---|---|
| 0–4 | 5 | the test holds reset for five cycles |
| 5 | 1 | the controller is idle; it takes the first instruction at the end of this cycle |
| 18, 19 | 1 | one extra instruction after the program (section 7) |
| 18, 19 | 1 | the PE half always runs one cycle behind, so the PEs finish one cycle after the buffer |

5 + 1 + 1 + 1 = 8. The last two rows share cycles 18 and 19: the extra
instruction's buffer half is in cycle 18 and its PE half, one cycle behind,
is in cycle 19. Without the extra instruction the run would be 19 cycles.

The test stops the count once the program is used up and both
`buf_inst_valid` and `pe_inst_valid` are 0 again. That happens in cycle 20,
after 20 cycles (numbers 0 to 19).

**For Part 3, see what the formula says about time.** In the INT8 test a tile
costs 1024 + 3 cycles. The 3 is nothing, and the fixed 8 is nothing. The
cycle count is, almost exactly, tiles × columns. The columns are fixed by the
matrix. So **the only way to cut cycles is fewer tiles, which means more rows
per tile, which means more PEs.**

The three official tests have the same number of tiles as each other. Their
matrices have 1024, 512 and 256 rows, and a PE holds 4, 2 and 1 rows, so each
test needs 256 PEs' worth of rows: 256 ÷ (number of PEs) tiles, rounded up.
Adding the three tests:

**total cycles = (1027 + 515 + 259) × tiles + 3 × 8 = 1801 × tiles + 24,
with tiles = 256 ÷ PEs, rounded up.**

| PEs | tiles | total cycles for the three tests |
|---|---|---|
| 16 | 16 | 28,840 |
| 32 | 8 | 14,432 |
| 64 | 4 | 7,228 |
| 128 | 2 | 3,626 |

With 16 PEs that is 16,440 + 8,248 + 4,152, lecture 00's three numbers.
Twice the PEs is half the cycles. It is also about twice the area and twice
the power, and the figure of merit multiplies all three; lecture 07 works out
who wins.

## 7. After the last WRITE

Lecture 04 met the extra instruction: the test sets `instruction_count` to 9,
one more than the program has, and word 8 of the instruction memory is 63
zeros, which decodes as `READ INT8 0 0 | MAC INT8`, run once. Here is what it
does to the end of the run.

- **Cycle 18.** The buffer half: MEM0 reads address 0 again. Harmless. In the
  same cycle `wr_pending` is 1 from tile 1's `WRITE`, and MEM2 address 1 is
  written. The answer is now complete.
- **Cycle 19.** The PE half: every PE does one MAC, in INT8 mode, on whatever
  is on its inputs. The accumulators end up holding leftovers.
- **Cycle 20.** Nothing is valid. The test compares MEM2 with the right
  answer.

Nobody reads the accumulators after cycle 19, and MEM2 was written before
they were disturbed. So the extra MAC changes nothing that is checked. It is
worth knowing it is there: if someone asks "what does your chip do after the
last instruction?", the answer is "one meaningless MAC, then it idles".

## Check yourself

1. With 16 PEs, which bits of `matrix_data` does PE 5 get? Write it as
   `matrix_data[high:low]`.
2. `` `PE_COUNT `` is changed to 64. How wide is `matrix_data`? Which bits
   does PE 0 get? What else in `top.sv` has to be edited by hand?
3. How many `processing_element` boxes does this make, and what are their
   names?
   ```systemverilog
   genvar k;
   generate
     for (k = 0; k < 3; k++) begin : g_x
       processing_element u_pe ( /* ports */ );
     end
   endgenerate
   ```
4. In cycle 11, which instruction is the buffer handling and which
   instruction are the PEs handling?
5. The second MAC of tile 1 multiplies by which vector element, in which
   cycle? In which cycle do the accumulators show its result, and what is it?
6. A matrix has 10 rows and 3 columns, still 2 PEs in INT16. How many cycles?
7. How many cycles do the three official tests take with 43 PEs? With 42?
   What does that tell you about choosing a PE count?
8. Why does `vector_data` have a fan-out that grows with the PE count, while
   each bit of `matrix_data` does not?

## Answers

1. start = 32 × (15 − 5) = 320, so `matrix_data[351:320]`.
2. 64 × 32 = 2048 bits. PE 0 gets start 32 × 63 = 2016, so
   `matrix_data[2047:2016]`. Nothing in `top.sv` is edited: the widths and the
   `for` all follow the macros.
3. Three: `g_x[0].u_pe`, `g_x[1].u_pe`, `g_x[2].u_pe`.
4. The buffer is handling WRITE (`WRITE 0 | NOP`). The PEs are handling OUT's
   PE half.
5. v[1] = −1, in cycle 15 (`pe_inst` is MAC and `vector_data` is −1). The
   result shows in cycle 16: 2, −6, 0, 0.
6. 10 rows at 4 rows per tile is 3 tiles. 3 × (3 + 3) + 8 = 26.
7. 256 ÷ 43 = 5.95, so 6 tiles: 1801 × 6 + 24 = 10,830. 256 ÷ 42 = 6.1, so 7
   tiles: 1801 × 7 + 24 = 12,631. Going from 43 to 42 costs a whole extra
   tile, while 44 PEs would take the same 6 tiles as 43 and only add area. So
   only some PE counts are worth having: the smallest count that reaches each
   number of tiles. From 16 tiles down to 2 those are 16, 18, 19, 20, 22, 24,
   26, 29, 32, 37, 43, 52, 64, 86, 128.
8. Every PE receives all 32 bits of `vector_data`, so each of those bits
   drives one input per PE. Each bit of `matrix_data` belongs to exactly one
   PE's slice, so it drives one PE however many there are.
