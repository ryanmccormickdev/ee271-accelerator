# Lecture 04 · Control

> **Level:** registers, plus the logic that decides what they take next
> **You arrive with:** registers, `if` / `else` as a MUX, keep · structs and the instruction's fields · memories and the read rule
> **You leave with:** state, state machine, state diagram, program counter · RTL: `typedef enum`, `||`, `else if` chains, `<=` to one field of a struct · all of `controller.sv` and `instruction_memory.sv`

## The problem

The buffer and the PEs have no plan of their own. In each cycle the buffer
does what `buf_inst` says and the PEs do what `pe_inst` says. Something has to
put the right 36 bits and the right 9 bits on those two buses, in every cycle.

Here is the whole test program, eight instructions, four per tile. The short
names in the first column are how this lecture refers to them. The number is
the instruction's position in the program, counted from 0; it matters in
section 8.

| short name | number | the instruction | runs |
|---|---|---|---|
| CLR | 0 | `NOP \| CLR INT16 \| 1 0 0` | once: every accumulator = 0 |
| MAC | 1 | `READ INT16 0 0 \| MAC INT16 \| 3 1 1` | three times: columns 0, 1, 2 |
| OUT | 2 | `NOP \| OUT INT16 \| 1 0 0` | once: accumulators to outputs |
| WRITE | 3 | `WRITE 0 \| NOP INT16 \| 1 0 0` | once: outputs to MEM2 address 0 |
| tile 1's CLR | 4 | `NOP \| CLR INT16 \| 1 0 0` | once |
| tile 1's MAC | 5 | `READ INT16 3 0 \| MAC INT16 \| 3 1 1` | three times: MEM0 addresses 3, 4, 5 |
| tile 1's OUT | 6 | `NOP \| OUT INT16 \| 1 0 0` | once |
| tile 1's WRITE | 7 | `WRITE 1 \| NOP INT16 \| 1 0 0` | once: outputs to MEM2 address 1 |

The run is 20 cycles. The MAC instruction, `READ INT16 0 0 | MAC INT16 | 3 1 1`,
has to become three cycles in a row: a READ with offsets 0 and 0, then 1 and
1, then 2 and 2. OUT has to follow in the very next cycle.

The box that does this is the **controller**, the "control" of lecture 01's
block diagram. To do it, the controller must remember three things from one
cycle to the next:

- which instruction it is running,
- how many repetitions are left,
- whether it is running anything at all.

Things to remember are registers (lecture 02). This lecture reads all of
`controller.sv`, and then the staff's `instruction_memory.sv`, which hands the
controller its instructions.

## 1. A register that holds an instruction

Line 29 of `controller.sv` is

```systemverilog
instruction_t cur;
```

That declares a 63-bit bus named `cur`, with lecture 01's instruction type.
Further down, `cur` is assigned with `<=` inside an `always_ff`. So by the
register rule `cur` is a register: 63 flip-flops. The name is short for
"current": it holds the instruction the controller is running now.

It is written to in two ways:

```systemverilog
cur       <= inst;                  // all 63 flip-flops take the bus inst
cur.count <= cur.count - 1'b1;      // only the 16 flip-flops of the count field
```

The second line is new: **a `<=` to one field of a struct**. A struct register
is flip-flops side by side, and a field is some of them. `cur.count <= ...`
wires the D inputs of those 16 flip-flops and says nothing about the other 47.
Lecture 02's keep rule then applies field by field: a field that a branch
doesn't mention keeps its value.

`cur.count - 1'b1` is a subtractor with the constant 1 on one input. The
register's own output goes in, and one less comes back to D. That is a counter
that counts down.

## 2. Repeating: count down, step the offsets

Lecture 01 said the `count` field holds the number of repetitions minus 1.
The MAC instruction runs three times, so it arrives with `count` = 2. Here is
`cur` in the recorded run while the controller runs it, with one cycle of CLR
before it and one cycle of OUT after it:

![Timing diagram, cycles 6 to 10. cur holds CLR in cycle 6, the MAC instruction in cycles 7, 8 and 9, OUT in cycle 10. cur.count is 0, then 2, 1, 0, then 0. cur.buf_instruction.mema_offset is 0 in cycles 6 and 7, 1 in cycle 8, 2 in cycle 9, 0 in cycle 10. cur.buf_instruction.memb_offset is the same: 0, 0, 1, 2, 0.](fig/04/rep-timing.svg)

| cycle | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|
| `cur` holds | CLR | MAC, 1st time | MAC, 2nd time | MAC, 3rd time | OUT |
| `cur.count` | 0 | 2 | 1 | 0 | 0 |
| `cur.buf_instruction.mema_offset` | 0 | 0 | 1 | 2 | 0 |
| `cur.buf_instruction.memb_offset` | 0 | 0 | 1 | 2 | 0 |

In cycles 7, 8 and 9 the offsets are (0, 0), (1, 1), (2, 2): the three READs.
Between one repetition and the next, three fields of `cur` change at the edge:

```systemverilog
cur.count                       <= cur.count - 1'b1;
cur.buf_instruction.mema_offset <= cur.buf_instruction.mema_offset + cur.mema_inc;
cur.buf_instruction.memb_offset <= cur.buf_instruction.memb_offset + cur.memb_inc;
```

`cur.mema_inc` is the instruction's own one-bit field. It is added as the
number 0 or 1. The MAC instruction has both increments 1 (the last two
numbers of `3 1 1`), so both offsets go up by one per repetition. An instruction with increments `0 0` would repeat with the
same offsets.

**The repetition in which `cur.count` reads 0 is the last one.** That is the
reason the field holds "repetitions minus 1": the test for "last" is an EQ
against zero, and an instruction that runs once arrives with `count` 0 and is
already on its last repetition.

## 3. Running or not: a state with a name

The third thing to remember is whether `cur` is being run at all. Before the
first instruction arrives, and after the last one finishes, it is not. One
flip-flop could hold that as 0 or 1. Lines 22 and 23 of `controller.sv` give
the two values names instead:

```systemverilog
typedef enum {IDLE, EXECUTING} fsm_t;
fsm_t state;
```

- `typedef enum {...} fsm_t;` makes a type whose values are a list of names.
  (`enum` is short for enumeration, a numbered list.) The names are numbered
  from 0 in the order written: `IDLE` is 0 and `EXECUTING` is 1.
- `fsm_t state;` declares a bus named `state` of that type. It is assigned with
  `<=` in an `always_ff`, so it is a register.

After that the code can say `state <= IDLE;` and `state == EXECUTING` instead
of 0 and 1. Like a macro or a struct, an enum adds no hardware. It names
values.

A register like this one, that records what a circuit is in the middle of
doing, holds the circuit's **state**. A circuit made of a state register, the
logic that picks its next value, and the logic that makes outputs from it, is a
**state machine**. The type name `fsm_t` stands for "finite-state machine",
the long name for the same thing: finite because the list of states is fixed.
Here it has two entries.

- **`IDLE`**: the controller is not running an instruction. Whatever is in
  `cur` is left over.
- **`EXECUTING`**: `cur` holds an instruction, and this cycle is one of its
  repetitions.

How many flip-flops is `state`? One, in the chip. The language makes an enum
32 bits wide when no width is written, but 31 of those bits are always 0.
The synthesis tool (lecture 03) notices. Its log from your Part 2 run,
`part2/unoptimized_verilog/synth/compile.log`, calls the register
`state_reg`, lists it as 32 flip-flops, and then prints, 31 times over, a
line like

```
Information: The register 'u_controller/state_reg[1]' is a constant and will be removed.
```

## 4. Two wires that decide everything

One new spelling first: **`x || y` is OR**, used between one-bit conditions,
the way `&&` is AND.

Lines 32 and 33:

```systemverilog
assign last_rep         = (state == EXECUTING) && (cur.count == '0);
assign inst_exec_begins = inst_valid && ((state == IDLE) || last_rep);  // no gap between instructions
```

**`last_rep`** reads: "this cycle is the last repetition of the instruction in
`cur`." It is an EQ on `state`, an EQ of `cur.count` against all zeros, and an
AND.

**`inst_exec_begins`** reads: "at the coming edge, I take the instruction that
is waiting on `inst`." It needs two things to be true.

- `inst_valid`: there is an instruction waiting. This wire comes in from
  outside the controller (section 8 shows from where) and means "`inst` is
  showing a real instruction of the program".
- `(state == IDLE) || last_rep`: the controller is free to take it. Either it
  is doing nothing, or it is finishing the current instruction *in this very
  cycle*.

The second case is why the comment says "no gap". Take cycle 9, the MAC's
third time: `cur.count` has counted 2, 1, 0 and now reads 0. It is the MAC's
last repetition, so `last_rep` is 1. OUT is waiting on `inst`, so
`inst_exec_begins` is 1 in that same cycle. At the edge that ends cycle 9,
`cur` takes OUT. Cycle 10 is already running it. No
cycle passes in which the controller has finished one instruction and not
started the next.

**What the name is about.** In every cycle there are two instructions in
view: the one in `cur`, which is running now, and the next one in the
program, which is waiting on the input `inst`. `inst_exec_begins` is about the
**waiting** one. It is 1 when the answer to "do I take the next instruction at
the coming edge?" is yes. So it is 1 in the *last* cycle of each instruction,
the cycle just before the next one begins. A clearer name would be "take
next". (Where the wire goes after it leaves the controller is section 8's
topic.)

Here is tile 0's program again (the table at the top of the lecture has both
tiles):

| short name | the instruction | runs |
|---|---|---|
| CLR | `NOP \| CLR INT16 \| 1 0 0` | once: every accumulator = 0 |
| MAC | `READ INT16 0 0 \| MAC INT16 \| 3 1 1` | three times, one column each |
| OUT | `NOP \| OUT INT16 \| 1 0 0` | once: accumulators to outputs |
| WRITE | `WRITE 0 \| NOP INT16 \| 1 0 0` | once: outputs to MEM2 |

After WRITE, tile 1 starts with its own CLR. The recorded run, from the first
cycle after reset:

| cycle | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|
| running now, in `cur` | nothing | CLR | MAC, 1st time | MAC, 2nd time | MAC, 3rd time | OUT | WRITE | tile 1's CLR |
| `cur.count` | 0 | 0 | 2 | 1 | 0 | 0 | 0 | 0 |
| `last_rep` | 0 | 1 | 0 | 0 | 1 | 1 | 1 | 1 |
| waiting, on `inst` | CLR | MAC | OUT | OUT | OUT | WRITE | tile 1's CLR | tile 1's MAC |
| `inst_exec_begins` | 1 | 1 | 0 | 0 | 1 | 1 | 1 | 1 |
| at the edge ending the cycle | take CLR | take MAC | next repetition | next repetition | take OUT | take WRITE | take tile 1's CLR | take tile 1's MAC |

It is 1 in most cycles, not only at the start. An instruction that runs once
(`count` 0, like CLR or OUT) is on its last repetition in its only cycle, so
`inst_exec_begins` is 1 in that cycle. It means "this one is done after this
cycle, take the next", not "this one is beginning". The only cycles where it
is 0 are 7 and 8, the MAC's first and second times. There the controller is
busy, and OUT waits on `inst` until cycle 9.

Both wires are `assign`s, so they are combinational: their values describe the
present cycle. What they control is what the registers take at the edge that
ends it.

## 5. `else if`: the first true condition wins

Lecture 02 said an `if` / `else` in front of a register is a MUX, and that a
missing `else` means "keep". The controller's main block uses a longer form.
Here is the smallest example of it:

```systemverilog
always_ff @(posedge clk)
  if (a)      q <= x;
  else if (b) q <= y;
```

Read it from the top. If `a` is 1, `q` takes `x`, and the rest is skipped. If
`a` is 0, the `else` part applies, and it is another `if`: when `b` is 1, `q`
takes `y`. When both are 0, no branch mentions `q`, so `q` keeps.

In hardware that is two MUXes in a row. The condition written **first** is the
MUX **nearest the register**, so it has the last word.

![Left to right: a 2-to-1 MUX with select b, whose input 1 is y and whose input 0 is q looped back from the register's output. Its output feeds input 0 of a second MUX with select a, whose input 1 is x. The second MUX feeds D of a REG 8 whose Q is the bus q. Every data line is an 8-bit bus; the selects a and b are single wires. Below: always_ff at posedge clk, if a q takes x, else if b q takes y. Tag 1 on the MUX with select a and on the if line: the first condition is the MUX nearest the register; when a is 1, q takes x whatever b is. Tag 2 on the MUX with select b and on the else if line: the second condition only matters when a is 0. Tag 3 on the looped-back wire: no final else, so when neither is 1 q keeps its value.](fig/04/map-else-if.svg)

A chain can have any number of `else if` links. Each adds one MUX, further
from the register. The rule stays the same: **go down the list, and the first
condition that is true decides. Everything after it is ignored.**

## 6. Now read your code: `controller.sv`

Here is the heart of the file, lines 22 to 52.

```systemverilog
typedef enum {IDLE, EXECUTING} fsm_t;
fsm_t state;

// START IMPLEMENTATION

// cur is the instruction being executed. Each repetition steps its offsets and counts its
// count down; the repetition with count 0 is the last.
instruction_t cur;
logic         last_rep;

assign last_rep         = (state == EXECUTING) && (cur.count == '0);
assign inst_exec_begins = inst_valid && ((state == IDLE) || last_rep);  // no gap between instructions

always_ff @(posedge clk, negedge rst_n) begin
    if (!rst_n) begin
        state <= IDLE;
        cur   <= '0;
    end else if (inst_exec_begins) begin
        state <= EXECUTING;
        cur   <= inst;
    end else if (last_rep) begin
        state <= IDLE;
    end else if (state == EXECUTING) begin
        cur.count                       <= cur.count - 1'b1;
        cur.buf_instruction.mema_offset <= cur.buf_instruction.mema_offset + cur.mema_inc;
        cur.buf_instruction.memb_offset <= cur.buf_instruction.memb_offset + cur.memb_inc;
    end
end

assign buf_inst       = cur.buf_instruction;
assign buf_inst_valid = (state == EXECUTING);
```

You have met every line except the shape of the `always_ff`. Apply the rules.

1. The block starts with `negedge rst_n` and `if (!rst_n)`: registers with an
   asynchronous reset. Two names are on the left of `<=` anywhere in the block,
   `state` and `cur`. So the block makes two registers: 1 + 63 flip-flops.
2. The first branch is the reset value: `IDLE`, and all zeros.
3. The other three branches are an `else if` chain. The first true one decides:

| branch, in order | when it is the one that decides | `state` takes | `cur` takes |
|---|---|---|---|
| `inst_exec_begins` | an instruction is waiting and the controller is idle or on a last repetition | `EXECUTING` | all of `inst` |
| `last_rep` | last repetition, and nothing is waiting | `IDLE` | keeps |
| `state == EXECUTING` | a repetition that is not the last | keeps | `count` − 1, offsets + their increments, the rest keeps |
| none of them | idle, and nothing is waiting | keeps | keeps |

The order matters twice.

- `inst_exec_begins` is above `last_rep`. On a last repetition with another
  instruction waiting, both are 1, and the first one decides: load the next
  instruction and stay in `EXECUTING`. The controller only drops to `IDLE`
  when nothing is waiting.
- `last_rep` is above `state == EXECUTING`. On a last repetition `cur.count`
  is 0. If the count-down branch were allowed to decide, the count would go
  from 0 to 65,535 (0 minus 1, in 16 bits) and the finished instruction would
  start repeating again. The `last_rep` branch is above it so that can't
  happen.

Here is the chain as hardware, for one field of `cur`. The code under it is
the real block with the `state` lines and the two offset lines left out.

> **✏️ Sketch 1 ★ / ✍️ Write 1: the chain in front of `cur.count`.** Draw the
> three MUXes, the subtractor and the register. Arrows: each MUX → its `else
> if`; the reset pin → `if (!rst_n)`.

![Three 2-to-1 MUXes in a row feed D of a REG 16 with a reset pin; its Q is cur.count, which loops back along the top. Nearest the register: a MUX with select inst_exec_begins, input 1 from inst.count. Its input 0 comes from the middle MUX, select last_rep, whose input 1 is cur.count. Its input 0 comes from the leftmost MUX, select state equals EXECUTING, whose input 1 is cur.count minus 1 from a subtract-1 block and whose input 0 is cur.count looped back. Every data line is a 16-bit bus; the three selects are single wires. Below is the always_ff block reduced to cur. Tag 1: reset is the register's reset pin, not a MUX. Tag 2: begins wins over everything else and loads the new instruction's count. Tag 3: on the last repetition, if nothing begins, keep. Tag 4: otherwise, while executing, count down by 1; not executing, keep.](fig/04/map-count.svg)

The `state` register has the same chain in front of its one flip-flop. Drawn
as states and arrows instead of MUXes, it is a **state diagram**: one circle
per state, and one arrow for each way the state can change at an edge, labelled
with the condition.

![Two circles, IDLE and EXECUTING. An arrow labelled rst_n = 0 enters IDLE. An arrow from IDLE to EXECUTING is labelled inst_exec_begins. An arrow from EXECUTING back to IDLE is labelled last_rep and not inst_valid. A loop on IDLE is labelled not inst_valid. A loop on EXECUTING has two labels, either of which keeps it there: not last_rep, and inst_exec_begins. Under IDLE: buf_inst_valid = 0. Under EXECUTING: buf_inst_valid = 1.](fig/04/state-diagram.svg)

Read the arrows against the table. In `IDLE`, `inst_exec_begins` is just
`inst_valid`. In `EXECUTING`, the controller stays put in two cases: on a
repetition that is not the last (`!last_rep`, where it steps `cur`), and when
it swaps a finished instruction for the next one (`inst_exec_begins`, where it
loads `cur`). It leaves only when `last_rep` is 1 and `inst_valid` is 0.

**The outputs** are the last two lines.

- `assign buf_inst = cur.buf_instruction;` The buffer's instruction is not a
  new register. It is 36 of `cur`'s 63 flip-flop outputs, wired straight to
  the output port. So the offsets the buffer sees are the stepped offsets of
  section 2: 0, 1, 2 across the MAC's three cycles.
- `assign buf_inst_valid = (state == EXECUTING);` The buffer half means
  something exactly when the controller is executing.

Lecture 02 already read the rest of the file, lines 54 to 63: `pe_inst` and
`pe_inst_valid` are `cur.pe_instruction` and `buf_inst_valid`, one cycle late.
That is the whole controller: 63 + 1 + 9 + 1 = **74 flip-flops**, a
subtractor, two adders, a few comparisons and some MUXes.

## 7. Watch it run

Here is tile 0 in the recorded run. Every row is a real signal of your design.
(`program_counter` is a register outside the controller. Section 8 reads it;
for now, it is the number, from the program table at the top, of the
instruction that `inst` is showing: 0 is CLR, 1 is the MAC, 2 is OUT, and so
on.)

![Timing diagram, cycles 5 to 12. state is IDLE in cycle 5 and EXECUTING from cycle 6. cur holds nothing in cycle 5, CLR in cycle 6, the MAC instruction in cycles 7 to 9, then OUT, WRITE and tile 1's CLR in cycles 10, 11 and 12. cur.count is 0 in cycles 5 and 6, then 2, 1, 0 in cycles 7, 8, 9, then 0. last_rep is 0 in cycle 5, 1 in cycle 6, 0 in cycles 7 and 8, 1 from cycle 9. inst_exec_begins is 1 in cycles 5 and 6, 0 in cycles 7 and 8, 1 from cycle 9. program_counter is 0, 1, then 2 for cycles 7 to 9, then 3, 4, 5. inst shows the instruction with that number: CLR, the MAC, OUT for cycles 7 to 9, then WRITE, tile 1's CLR, tile 1's MAC.](fig/04/tile0-timing.svg)

And the whole run, from the first cycle after reset to the end:

| cycle | `state` | `cur` holds | `cur.count` | `last_rep` | `inst_exec_begins` |
|---|---|---|---|---|---|
| 5 | IDLE | zeros, from reset | 0 | 0 | 1 |
| 6 | EXECUTING | CLR: `NOP \| CLR` | 0 | 1 | 1 |
| 7 | EXECUTING | MAC, 1st time: `READ 0 0 \| MAC` | 2 | 0 | 0 |
| 8 | EXECUTING | MAC, 2nd time: `READ 1 1 \| MAC` | 1 | 0 | 0 |
| 9 | EXECUTING | MAC, 3rd time: `READ 2 2 \| MAC` | 0 | 1 | 1 |
| 10 | EXECUTING | OUT: `NOP \| OUT` | 0 | 1 | 1 |
| 11 | EXECUTING | WRITE: `WRITE 0 \| NOP` | 0 | 1 | 1 |
| 12 | EXECUTING | tile 1's CLR: `NOP \| CLR` | 0 | 1 | 1 |
| 13 | EXECUTING | tile 1's MAC, 1st time: `READ 3 0 \| MAC` | 2 | 0 | 0 |
| 14 | EXECUTING | tile 1's MAC, 2nd time: `READ 4 1 \| MAC` | 1 | 0 | 0 |
| 15 | EXECUTING | tile 1's MAC, 3rd time: `READ 5 2 \| MAC` | 0 | 1 | 1 |
| 16 | EXECUTING | tile 1's OUT: `NOP \| OUT` | 0 | 1 | 1 |
| 17 | EXECUTING | tile 1's WRITE: `WRITE 1 \| NOP` | 0 | 1 | 1 |
| 18 | EXECUTING | the all-zeros word after the program (explained below) | 0 | 1 | 0 |
| 19 | IDLE | still the all-zeros word | 0 | 0 | 0 |
| 20 | IDLE | still the all-zeros word | 0 | 0 | 0 |

One input is missing from the table: `inst_valid`. It is 1 in cycles 5 to 17
and 0 from cycle 18 on. (Section 8 shows why.)

Walk through the cycles that are different from their neighbours.

- **Cycle 5.** Reset has just ended. `state` is `IDLE` and `cur` is zeros.
  `inst_valid` is 1, so `inst_exec_begins` is 1 through its `state == IDLE`
  half. At the edge, `cur` takes CLR.
- **Cycle 6.** CLR runs once, so its `count` is 0 and this cycle is already
  its last: `last_rep` is 1, and `inst_exec_begins` is 1 through its
  `last_rep` half. At the edge, `cur` takes the MAC instruction.
- **Cycles 7 and 8.** `cur.count` is 2, then 1. Neither `inst_exec_begins` nor
  `last_rep` is 1, so the third branch decides: count down, step the offsets.
- **Cycle 9.** `cur.count` is 0. The MAC's last repetition, and OUT is
  taken at the edge.
- **Cycles 10 to 17.** The same two patterns again. An instruction that runs
  once takes one cycle, and tile 1's MAC takes three.
- **Cycle 18.** `last_rep` is 1 but `inst_valid` is 0: nothing is waiting. For
  the only time in the run, the `last_rep` branch decides, and `state` goes to
  `IDLE`.
- **Cycles 19 and 20.** No branch is true. Everything keeps.

`state` is `EXECUTING` for 13 cycles, 6 to 18, and each of them is one
repetition of one instruction. The controller adds no cycles of its own.

Two things in the table need explaining.

**There is a ninth instruction, all zeros.** The program has eight
instructions, numbered 0 to 7 in the table at the top. But the chip is told
how many to run by its input `instruction_count`, and the staff's test always
sets that to the number of lines in the program plus one. Here it is 9, so the
chip also runs number 8, the word just past the end of the program. The
assembler (the staff's tool that turns the program into bits) fills every
unused word with zeros, so number 8 is 63 zeros. Decode that with lecture 01's
layout: buffer opcode 0 is READ, PE opcode 0 with value 0 is MAC, every mode is
0 (INT8), `count` is 0. It is `READ INT8 0 0 | MAC INT8`, run once. It reads
and multiplies one more time, after the last WRITE, so nothing it does reaches
MEM2. It costs one cycle. Lecture 00's cycle formula, tiles times (columns
plus 3), plus 8, has a fixed 8 cycles that don't depend on the matrix; this is one of
them, and lecture 05 accounts for the other seven.

**`IDLE` is only the two ends.** The controller is in `IDLE` during reset, in
cycle 5, and from cycle 19 on. In between it never goes back, because
`inst_exec_begins` always catches the next instruction on the last repetition
of the one before.

## 8. Now read the staff's code: `instruction_memory.sv`

The controller takes whatever is on `inst` whenever `inst_exec_begins` is 1.
For that to work, the *right* instruction must already be sitting on `inst` in
that cycle. Making that true is the instruction memory's whole job. Here are
lines 15 to 45, everything after its port list. (The file has no `` `include ``
line of its own. It uses the macros and types anyway, because `defines.sv` is
read before it.)

```systemverilog
// Internal Program Counter
logic [`IMEM_ADDR_WIDTH-1:0] program_counter;
logic [`IMEM_ADDR_WIDTH-1:0] memory_address;

// Internal Instruction Memory
array #(
    .DW(`FULL_INSTRUCTION_BITWIDTH), 
    .NW(`IMEM_DEPTH), 
    .AW(`IMEM_ADDR_WIDTH)
) u_instruction_memory (
    .clk(clk),
    .cen('0),
    .wen('1),
    .gwen('1),
    .a(memory_address),
    .d('0),
    .q(inst)
);

// Assigning Inst Valid
assign inst_valid = (~rst_n) ? '0 : program_counter < instruction_count;
assign memory_address = ((advance_pointer == '1) && (program_counter < instruction_count)) ? program_counter + 1 : program_counter;

// Initializing Program Counter to Zero and Incrementing on Advance Pointer
always_ff @(posedge clk, negedge rst_n) begin
    if(rst_n == '0) begin
        program_counter <= '0;
    end else begin
        program_counter <= ((advance_pointer == '1) && (program_counter < instruction_count)) ? program_counter + 1 : program_counter;
    end
end
```

**The memory.** It is the same `array` module as MEM0, MEM1 and MEM2 (lecture
03), with these parameters: `` `FULL_INSTRUCTION_BITWIDTH `` is 63,
`` `IMEM_DEPTH `` is 128 and `` `IMEM_ADDR_WIDTH `` is 7. So it is 128 words
of 63 bits, with a 7-bit address. `cen` is tied to 0: always enabled. `wen`
and `gwen` are tied to 1: never written. (The test puts the program in it
before the run starts, the way it fills MEM0 and MEM1.) Its read data `q` is
wired straight to the module's output `inst`.

**The register.** `program_counter` is the only register here: 7 flip-flops,
reset to 0. `if(rst_n == '0)` is `if (!rst_n)` in different words, and
`advance_pointer == '1` just means "`advance_pointer` is 1". **Program
counter** is the usual name for a register that says how far through a program
a machine is.

**One expression, written twice.** The right-hand side of the
`memory_address` line and the right-hand side of the `program_counter <=` line
are the same text:

```systemverilog
((advance_pointer == '1) && (program_counter < instruction_count)) ? program_counter + 1 : program_counter
```

It is a MUX. When the controller says "advance" and the program hasn't run
out, it gives `program_counter + 1`. Otherwise it gives `program_counter`.
That one value goes to two places: the D input of the `program_counter`
register, and the address pin of the memory.

> **✏️ Sketch 2 ★ / ✍️ Write 2: the instruction memory.** Draw the MUX, the
> `+ 1`, the register and the memory. Mark the wire that goes to both D and
> `a`.

![A 2-to-1 MUX whose input 1 is program_counter plus 1 and whose input 0 is program_counter, looped back from the register, both 7-bit buses. Its select, a single wire, named advance, is advance_pointer AND program_counter less than instruction_count. The MUX's output is the 7-bit wire memory_address. It goes to D of a REG 7 with a reset pin, whose Q is program_counter, and also down to the address pin a of the array, 128 words of 63 bits, whose q is the 63-bit bus inst. Tag 1 on the register: program_counter is the number of the instruction that inst is showing. Tag 2 on the MUX: program_counter plus 1 when advancing, else program_counter. Tag 3 on the wire: the MUX's output goes to the register's D and to the memory's address. Tag 4 on the memory: the memory and the register take it at the same rising edge.](fig/04/imem.svg)

**Why the address is not simply `program_counter`.** Take cycle 5. `inst`
shows CLR (number 0), and the controller says "advance": it will take CLR at
the edge. In cycle 6 it runs CLR, which runs only once, so in cycle 6 it
already needs the MAC instruction (number 1) on `inst`.

Now use lecture 03's read rule: the word that `q` shows in cycle 6 is the one
whose address was on `a` in cycle 5. So in cycle 5 the address has to be 1. But
in cycle 5 `program_counter` is still 0. It only becomes 1 at the edge. If the
address were wired to `program_counter`, the MAC instruction would show up in
cycle 7, one cycle too late.

So the address is taken from one step earlier: not the register's output, but
the value **about to go into** the register. The register and the memory then
take the same number at the same edge, and this stays true forever after:

**In every cycle, `inst` shows instruction number `program_counter`** (the
number column of the program table at the top).

Here are the real values. `memory_address` runs one ahead exactly in the
cycles where `advance_pointer` is 1.

| cycle | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|
| `advance_pointer` | 1 | 1 | 0 | 0 | 1 | 1 |
| `program_counter` | 0 | 1 | 2 | 2 | 2 | 3 |
| `memory_address` | 1 | 2 | 2 | 2 | 3 | 4 |
| `inst` shows | CLR (0) | MAC (1) | OUT (2) | OUT (2) | OUT (2) | WRITE (3) |

In cycles 7 and 8 the controller is in the middle of the MAC instruction and
isn't advancing. The address equals `program_counter`, the memory reads word 2
again at each edge, and `inst` holds OUT steady until it is wanted.

**`inst_valid`.** `(~rst_n) ? '0 : program_counter < instruction_count` is 0
during reset, and after that it is 1 while `program_counter` is less than
`instruction_count`. With `instruction_count` 9, it is 1 while `inst` shows
numbers 0 to 8 (the eight real instructions and the all-zeros one after
them), and it drops to 0 when `program_counter` reaches 9. The
same comparison inside the MUX's select stops `program_counter` from counting
past 9. Here is the end of the run:

| cycle | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|
| `advance_pointer` | 1 | 1 | 0 | 0 | 0 |
| `program_counter` | 7 | 8 | 9 | 9 | 9 |
| `inst` shows | tile 1's WRITE (7) | all zeros (8) | word 9, zeros | word 9, zeros | word 9, zeros |
| `memory_address` | 8 | 9 | 9 | 9 | 9 |
| `inst_valid` | 1 | 1 | 0 | 0 | 0 |

From cycle 18 on, `inst` shows word 9 of the memory. It is zeros too, and it is
never taken, because `inst_valid` is 0.

**How cycle 5 comes to be ready.** During reset `program_counter` is held at
0 and `inst_valid` at 0. So the controller's `inst_exec_begins` is 0,
`advance_pointer` is 0, and `memory_address` is 0. The clock still ticks
during reset, and the memory is always enabled, so it reads word 0 at every
edge. From cycle 1 on, `inst` shows CLR, number 0. When `rst_n` rises,
`inst_valid` becomes 1 with no clock edge needed, and the controller begins.

Put the two modules together, and this is everything that passes between
them:

- `inst` and `inst_valid` say "here is instruction number `program_counter`,
  and it is real".
- `inst_exec_begins`, arriving as `advance_pointer`, says "I am taking it at
  this edge".
- At that edge three things happen at once: `cur` takes `inst`,
  `program_counter` goes up by 1, and the memory reads the next word.

## Check yourself

1. An instruction arrives with `count` = 0. For how many cycles does `cur`
   hold it? With `count` = 5?
2. `READ INT16 3 0 | MAC INT16 | 3 1 0` runs. What are `buf_inst.mema_offset`
   and `buf_inst.memb_offset` in each of its cycles?
3. In cycle 9 of the recorded run (the MAC instruction's third time), what are
   `state`, `cur.count`, `last_rep` and `inst_exec_begins`? Which branch of the `always_ff` decides at the edge
   that ends cycle 9, and what does `cur` hold in cycle 10?
4. In cycle 5, `last_rep` is 0. Why is `inst_exec_begins` 1 anyway?
5. Suppose line 33 were `assign inst_exec_begins = inst_valid && (state == IDLE);`.
   What would the run look like? Would the answer in MEM2 still be right?
6. Why does the instruction memory put `program_counter + 1` on the memory's
   address when it advances, instead of `program_counter`?
7. How many flip-flops are in `controller.sv`, and what are they? How many in
   `instruction_memory.sv`, not counting the memory itself?
8. Point to the state machine in your design. What are its states, and what
   makes it leave each one? (An oral-exam style question.)

## Answers

1. One cycle: it is on its last repetition as soon as it arrives. With
   `count` = 5, six cycles: the count reads 5, 4, 3, 2, 1, 0.
2. Three cycles. `mema_offset` is 3, 4, 5. `memb_offset` is 0, 0, 0, because
   its increment is 0.
3. `EXECUTING`, 0, 1 and 1. The `inst_exec_begins` branch decides, because it
   comes first. `cur` takes `inst`, which is showing OUT, so in cycle 10 `cur`
   holds OUT, `NOP | OUT`.
4. `inst_exec_begins` is `inst_valid && ((state == IDLE) || last_rep)`. In
   cycle 5 `state` is `IDLE` and `inst_valid` is 1, so the OR is 1 through its
   first half.
5. The controller could only take an instruction while idle. After each
   instruction's last repetition, the `last_rep` branch would send it to
   `IDLE` for one cycle, and only then would the next instruction begin. That
   is one wasted cycle between each pair of instructions, 8 in the example.
   MEM2 would still be right. (Simulating that change gives the right MEM2 in
   28 cycles instead of 20.)
6. Because the memory's read data comes one cycle after its address. The
   controller may need the next instruction in the very next cycle, so the
   address of the next instruction has to be on `a` in the same cycle that
   `advance_pointer` is 1. `program_counter` itself doesn't change until the
   edge.
7. Controller: 74. `cur` is 63, `state` is 1 (declared as 32, of which
   synthesis removes 31), `pe_inst` is 9 and `pe_inst_valid` is 1. Instruction
   memory: 7, the `program_counter`.
8. The `state` register in `controller.sv`, with the `else if` chain in front
   of it. `IDLE`: not running an instruction; it leaves when `inst_valid` is 1
   (`inst_exec_begins`). `EXECUTING`: `cur` is being run, one repetition per
   cycle; it leaves when the last repetition (`cur.count` is 0) comes and no
   instruction is waiting (`inst_valid` is 0). Its outputs are `buf_inst_valid`
   (1 in `EXECUTING`) and, through `inst_exec_begins`, the signal that loads
   `cur` and advances the instruction memory.
