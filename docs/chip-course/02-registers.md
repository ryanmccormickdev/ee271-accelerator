# Lecture 02 · Registers

> **Level:** the first hardware that remembers
> **You arrive with:** MUX, EQ, AND · `assign` · lecture 01's structs and macros
> **You leave with:** clock, rising edge, cycle, DFF, register, delay register, reset, active-low · RTL: `always_ff @(posedge clk)`, `<=`, the register rule, `begin` / `end`, `negedge rst_n`, `if` / `else` in a register, `!`, `&&`, `'0`

## The problem

Everything you have written so far is **combinational**: the outputs depend
only on what the inputs are right now. Change an input and, one gate delay
later, the output follows. An `assign` has no past.

The chip of lecture 00 needs a past. A lane must hold its running sum from one
step to the next. The controller must hold the instruction it is repeating.
The buffer must remember which vector element it asked for a moment ago. Each
of those is a **register**, and this lecture is how to read one.

EE 271's lectures built the flip-flop out of transistors and gave it setup and
hold times. Here it is a box with a one-sentence contract, and the contract is
all your RTL relies on.

## 1. The flip-flop as a box

The chip has one **clock**: a wire, named `clk`, that goes 0, 1, 0, 1 forever
at a steady rate. The instant it goes from 0 to 1 is a **rising edge**. The
stretch of time from one rising edge to the next is one **cycle**. (Your Part 2
design was built for a cycle of 2.0 ns.)

A **D flip-flop**, or **DFF**, has an input D, an output Q, and a clock pin
drawn as a small triangle. Its contract:

**At each rising edge, Q takes the value D had just before the edge. Q then
holds that value, whatever D does, until the next rising edge.**

So a flip-flop is one bit of memory that updates once per cycle. A
**register** is several flip-flops side by side sharing the clock: a 16-bit
register is 16 flip-flops and remembers a 16-bit bus.

![Left: a box labelled DFF with input D, output Q and a clock triangle fed by clk; note: one bit, Q takes D at each rising edge of clk. Right: a box labelled REG 16 with a 16-bit bus into D and a 16-bit bus out of Q and the same clock triangle; note: sixteen DFFs sharing one clk.](fig/02/dff-reg.svg)

## 2. Writing it down: `always_ff` and `<=`

Here is a register from your `buffer.sv`, with its reset left out for a moment
(section 5 puts it back):

```systemverilog
logic [15:0] memb_q;

always_ff @(posedge clk)
  memb_q <= buf_inst.memb_offset;
```

Read it in three pieces.

- `always_ff @(posedge clk)` says: what follows describes flip-flops, and they
  act at the rising edge of `clk`. (`posedge` is "positive edge", another name
  for rising edge. `ff` is flip-flop.)
- `<=` is the **register arrow**. Read it as "takes, at the edge".
  `memb_q <= buf_inst.memb_offset;` says: at each rising edge, `memb_q` takes
  the value `buf_inst.memb_offset` had just before it.
- `logic [15:0] memb_q;` declares the name, as for any internal bus.

**The register rule: every name on the left of a `<=` inside an `always_ff` is
a register, one flip-flop per bit. The expression on the right is what is
wired to its D input.**

That one rule turns any `always_ff` block into a drawing. Here `memb_q` is 16
bits, so it is a REG 16; its D input is the bus `buf_inst.memb_offset`; its Q
output is the bus named `memb_q`.

> **✏️ Sketch 1 ★ / ✍️ Write 1: one register.** Draw the REG 16 and copy the
> code beside it. Arrows: the box → `memb_q` on the left of `<=`; the wire into
> D → the right-hand side; the triangle → `@(posedge clk)`.

![Left: a REG 16 box; the bus buf_inst.memb_offset, 16 bits, enters D; the output Q is the 16-bit bus memb_q; clk enters the clock triangle. Right: the four lines of RTL. Tag 1 on the box and on the declaration: memb_q, assigned with the register arrow, is the register, 16 flip-flops. Tag 2 on the D wire and on the right-hand side: the right-hand side is the wire into D. Tag 3 on the clock triangle and on always_ff at posedge clk.](fig/02/map-memb-q.svg)

Compare with what you know. `assign y = x;` is a wire: `y` *is* `x`, always.
`y <= x;` inside an `always_ff` is a register: `y` is what `x` *was* at the
last rising edge.

## 3. One cycle late

What does `memb_q` look like next to its input? Here they are in the recorded
run of the example, during cycles 6 to 11. Each column of a **timing diagram**
is one cycle; time runs left to right; the `clk` row shows the rising edge at
the start of each cycle.

![Timing diagram, cycles 6 to 11. buf_inst.memb_offset is 0 in cycles 6 and 7, 1 in cycle 8, 2 in cycle 9, 0 in cycles 10 and 11. memb_q is 0 in cycles 6, 7 and 8, 1 in cycle 9, 2 in cycle 10, 0 in cycle 11.](fig/02/delay-timing.svg)

| cycle | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|
| `buf_inst.memb_offset` | 0 | 0 | 1 | 2 | 0 | 0 |
| `memb_q` | 0 | 0 | 0 | 1 | 2 | 0 |

The bottom row is the top row shifted right by one cycle. In cycle 8 the input
is 1; at the edge that ends cycle 8 the register takes it; so in cycle 9
`memb_q` is 1.

A register whose D is wired straight to some signal, with nothing in between,
is a **delay register**: its output is that signal, one cycle late. The `_q`
on the end of the name is a habit that means "a registered copy". The values
0, 1, 2 are lecture 00's vector element numbers during the three MACs, and
lecture 03 shows why the buffer needs last cycle's copy.

## 4. Several registers in one block

One `always_ff` can hold many `<=` lines. `begin` and `end` group them, the way
braces do in C++:

```systemverilog
always_ff @(posedge clk) begin
  memb_q  <= buf_inst.memb_offset;
  mode_q  <= buf_inst.mode;
  wr_addr <= buf_inst.mema_offset;
end
```

By the register rule this is three registers: `memb_q` (16 bits), `mode_q`
(2 bits) and `wr_addr` (16 bits). Two things are different from a program:

- **They all act at the same instant**, the rising edge. The lines are not
  steps; they are three boxes side by side.
- **The order of the lines doesn't matter.** Every right-hand side uses the
  values from just before the edge. So `a <= b; b <= a;` swaps `a` and `b`:
  each takes the other's old value.

## 5. Reset: a known starting value

When power comes on, a flip-flop holds a 0 or a 1 and nothing says which. The
chip needs to start from a known state, so every register gets a **reset**: an
extra input that forces it to a chosen value.

The chip's reset wire is `rst_n`. The `_n` means **active-low**: the wire means
"reset!" when it is 0, and "run normally" when it is 1. The test holds `rst_n`
at 0 for the first five cycles (cycles 0 to 4 of the recorded run) and then
raises it to 1 for good.

Here is a one-bit register from your `buffer.sv`, complete:

```systemverilog
logic wr_pending;

always_ff @(posedge clk, negedge rst_n)
  if (!rst_n)
    wr_pending <= 1'b0;
  else
    wr_pending <= buf_inst_valid && (buf_inst.opcode == `BUF_WRITE);
```

Four new spellings, one new idea:

- `!x` is NOT, used on a one-bit condition. `!rst_n` is 1 while `rst_n` is 0:
  it reads "reset is active".
- `x && y` is AND, used between one-bit conditions.
- `negedge rst_n` is "negative edge of `rst_n`", the instant it falls from 1
  to 0. The comma in `@(posedge clk, negedge rst_n)` means "or": these
  flip-flops act on either event.
- `if (...) ... else ...` chooses which value the register takes. Section 6 is
  about the general case; this particular shape is special.

The new idea: **this exact shape is how a register with a reset is written.**
The `negedge rst_n` in the first line, together with `if (!rst_n)` as the very
first thing in the block, makes a flip-flop with a reset pin. While `rst_n` is
0 the flip-flop is forced to the value in the `if` branch (here 0), at once,
without waiting for a clock edge. That is why it is called an **asynchronous**
reset: it doesn't wait for the clock. Once `rst_n` is 1, the `else` branch is
an ordinary register: at each rising edge, `wr_pending` takes the value on the
right.

So the drawing is a DFF with a reset pin, and on its D input a small piece of
logic: an EQ comparing the instruction's opcode with 1 (the text of
`` `BUF_WRITE ``), ANDed with `buf_inst_valid`.

> **✏️ Sketch 2 / ✍️ Write 2: a register with reset and logic on D.** Draw
> the EQ, the AND and the DFF. Arrows: the DFF → `wr_pending`; the reset pin
> and its bubble → `if (!rst_n)`; the EQ → `==`; the AND → `&&`.

![Left: buf_inst.opcode, 2 bits, and the constant 1, which is the macro BUF_WRITE, enter a block EQ. EQ's output and the wire buf_inst_valid enter an AND gate. The AND's output goes to D of a DFF whose Q is wr_pending. The DFF has a clock triangle fed by clk and a reset pin R with a bubble, fed by rst_n. Right: the RTL. Tag 1: wr_pending is one flip-flop. Tag 2: the else branch is the logic on D, an EQ and an AND. Tag 3: the if not rst_n branch is the reset pin R; the bubble means it acts when rst_n is 0.](fig/02/map-wr-pending.svg)

In words: `wr_pending` is 1 in a cycle exactly when the cycle before it carried
a valid WRITE. It is "there was a WRITE last cycle", remembered for one cycle.

One last spelling. To reset a wide register you write

```systemverilog
memb_q <= '0;
```

`'0` (apostrophe, zero) means "all zeros, as many bits as needed". It saves
writing `16'd0` and getting the 16 wrong. `'1` is all ones.

## 6. `if` and `else` in front of a register

Inside an `always_ff`, an `if` / `else` decides what the register takes. In
hardware a choice between two values is a MUX, so:

![Left: a 2-to-1 MUX with input 1 fed by a, input 0 fed by b, both 8-bit buses, and select fed by the single wire load; its 8-bit output goes to D of a REG 8 whose Q is the 8-bit bus q; clk enters the clock triangle. Right: always_ff at posedge clk, if load q takes a, else q takes b. Tag 1: q is one register, one name and one REG, however many branches assign it. Tag 2: if / else is a MUX in front of D, and the condition is its select.](fig/02/map-if-else.svg)

Two rules follow.

- **One name, one register.** `q` appears on the left of two `<=` lines, but it
  is one register. The branches only decide what reaches its D.
- **A branch that doesn't mention the register means "keep".** If there is no
  `else`, then when the condition is false the register holds its value. In
  hardware the MUX's other input is the register's own Q, looped back:

![Left: a 2-to-1 MUX whose input 1 is d and whose input 0 is the flip-flop's own output q, looped back; select is en; the MUX output feeds D of a DFF. Right: always_ff at posedge clk, if en q takes d. Tag 1: q is the flip-flop. Tag 2: the if is the MUX in front of D. Tag 3: no else: with en equal to 0, q keeps its value, which is the wire looping back.](fig/02/map-keep.svg)

This is how a register is made to update only on some cycles: the condition is
its **enable**. Lecture 04's controller uses a longer version, `if` … `else
if` … `else if`, which is a chain of MUXes where the first true condition wins.

## 7. Now read your code

You can now read two complete blocks of the real design. First, `buffer.sv`
lines 20 to 39:

```systemverilog
// Reads return data one cycle later, so keep last cycle's vector offset/mode (to pick the
// element out of the returned word) and whether last cycle was a WRITE.
logic [`BUF_MEMB_OFFSET_BITWIDTH-1:0] memb_q;
logic [`BUF_MODE_BITWIDTH-1:0]        mode_q;
logic                                 wr_pending;
logic [`MEM2_ADDR_WIDTH-1:0]          wr_addr;

always_ff @(posedge clk, negedge rst_n) begin
    if (!rst_n) begin
        memb_q     <= '0;
        mode_q     <= '0;
        wr_pending <= 1'b0;
        wr_addr    <= '0;
    end else begin
        memb_q     <= buf_inst.memb_offset;
        mode_q     <= buf_inst.mode;
        wr_pending <= buf_inst_valid && (buf_inst.opcode == `BUF_WRITE);
        wr_addr    <= buf_inst.mema_offset;
    end
end
```

Apply the rules in order.

1. The first line of the block has `negedge rst_n`, and the block opens with
   `if (!rst_n)`: these are registers with an asynchronous reset.
2. Four names are on the left of `<=`: four registers. Their widths come from
   the declarations: 16, 2, 1 and 16 bits. That is **35 flip-flops**.
3. The `if` branch says what reset forces them to: all zeros.
4. The `else` branch says what is wired to each D:

| register | bits | D is wired to | so the register holds |
|---|---|---|---|
| `memb_q` | 16 | `buf_inst.memb_offset` | last cycle's vector element number |
| `mode_q` | 2 | `buf_inst.mode` | last cycle's mode |
| `wr_pending` | 1 | the EQ and AND of section 5 | 1 if last cycle was a valid WRITE |
| `wr_addr` | 16 | `buf_inst.mema_offset` | last cycle's address *a* |

Every one of them is "something about the buffer instruction, one cycle late".
The comment at the top says why in one line, and lecture 03 unpacks it.

Second, `controller.sv` lines 54 to 63:

```systemverilog
// The PE half goes out one cycle later, when the buffer's read data arrives.
always_ff @(posedge clk, negedge rst_n) begin
    if (!rst_n) begin
        pe_inst       <= '0;
        pe_inst_valid <= 1'b0;
    end else begin
        pe_inst       <= cur.pe_instruction;
        pe_inst_valid <= buf_inst_valid;
    end
end
```

Two registers: `pe_inst` (a `pe_inst_t`, so 9 bits) and `pe_inst_valid`
(1 bit). Both are delay registers. `pe_inst` is one cycle behind
`cur.pe_instruction` (`cur` is the instruction the controller is running;
lecture 04), and `pe_inst_valid` is one cycle behind `buf_inst_valid`.

Notice that `pe_inst` and `pe_inst_valid` are **output ports** of the
controller (lecture 01's block diagram). An output can be a register: the
flip-flops' Q pins are the port's wires.

You have now seen the idea that the whole design turns on, twice: **the buffer
half of an instruction acts in one cycle, and the PE half acts one cycle
later.** These ten flip-flops are what make the PE half late.

Here is that lag in the recorded run, for tile 0. The left column is what
`buf_inst` carries in each cycle; the right column is what `pe_inst` carries.
Each instruction's PE half appears one row below its buffer half.

| cycle | `buf_inst` (buffer half) | `pe_inst` (PE half) | from instruction |
|---|---|---|---|
| 6 | NOP | (not valid yet) | 0 |
| 7 | READ, offsets 0, 0 | CLR | 1, and 0's PE half |
| 8 | READ, offsets 1, 1 | MAC | 1 |
| 9 | READ, offsets 2, 2 | MAC | 1 |
| 10 | NOP | MAC | 2, and the last of 1's PE half |
| 11 | WRITE 0 | OUT | 3, and 2's PE half |
| 12 | NOP | NOP | 4, and 3's PE half |

## Check yourself

1. How many flip-flops does this make, and what is on each D?
   ```systemverilog
   logic [7:0] a, b;
   always_ff @(posedge clk) begin
     a <= b;
     b <= a + 8'd1;
   end
   ```
2. In question 1, `a` is 5 and `b` is 9 during some cycle. What are they
   during the next cycle?
3. Draw the hardware for:
   ```systemverilog
   always_ff @(posedge clk)
     if (start) count <= 8'd0;
     else       count <= count + 8'd1;
   ```
4. In the recorded run, cycle 11 carries a valid `WRITE 0`. In which cycle is
   `wr_pending` 1? What is `wr_addr` in that cycle?
5. `rst_n` is 0. What is `pe_inst_valid`? Does it matter what `clk` is doing?
6. Why is `wr_pending <= ...` written with `<=` while lecture 01's wires were
   written with `assign`? What would change if it were
   ``assign wr_pending = buf_inst_valid && (buf_inst.opcode == `BUF_WRITE);``?

## Answers

1. 16 flip-flops: two 8-bit registers. D of `a` is wired to `b`. D of `b` is
   wired to the output of an adder computing `a + 1`.
2. `a` is 9 and `b` is 6. Both right-hand sides use the old values: `a` takes
   old `b` (9), `b` takes old `a` + 1 (6).
3. A REG 8 named `count`. In front of its D, a 2-to-1 MUX with select `start`:
   input 1 is the constant 0, input 0 is the output of an adder whose inputs
   are `count` (the register's own Q, looped back) and the constant 1. It is a
   counter that restarts from 0 whenever `start` is 1.
4. Cycle 12, one cycle after the WRITE. `wr_addr` is 0 in cycle 12: it took
   `buf_inst.mema_offset`, which was the WRITE's address 0, at the same edge.
5. 0. No: the reset is asynchronous, so the flip-flop is held at 0 for as long
   as `rst_n` is 0, with or without clock edges.
6. `<=` in an `always_ff` makes a flip-flop: `wr_pending` is the condition as
   it was last cycle. With `assign` there would be no flip-flop: `wr_pending`
   would be 1 during the WRITE's own cycle, one cycle earlier than the design
   needs. (Lecture 03 shows why it must be the later cycle.)
