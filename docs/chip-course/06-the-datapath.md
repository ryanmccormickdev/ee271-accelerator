# Lecture 06 · The datapath

> **Level:** the arithmetic. The last RTL file.
> **You arrive with:** registers · `always_comb`, `case` · `else if` chains · `for` in a `generate`, `x[start +: width]` · lecture 00's lanes, CLR, MAC, OUT · two's complement
> **You leave with:** next-value style, default assignment, `default:` · `for` inside `always_comb` · sign extension, `$signed`, signed literals, the cast `16'(x)` · `*`, `>` · `function` · all of `processing_element.sv` · where a PE's delay, area and power are

## The problem

Three of the four boxes in lecture 01's block diagram (the instruction memory,
the controller and the buffer) only move data around, and `top.sv` is the
wiring between them. Not one of them computes a number.

`processing_element.sv` does. It is 106 lines, it is the **datapath**, and the
chip holds 16 copies of it. Whatever this file costs in area, delay and power,
the chip pays 16 times, so it is the file Part 3 is mostly about.

Two things make it the hardest of the four to read:

- **One PE is 4 lanes, or 2, or 1**, depending on the mode. So every operation
  is written three times, once per mode.
- **The numbers are signed, and wires are not.** A bus is a row of bits. The
  code has to say, every time, that a row of bits is a two's-complement number.

Against that, the file's structure is the simplest of the four: two registers
and one `always_comb`. Start there.

## 1. The shape of the file

Here are the declarations (lines 25 to 30) and the last block of the file
(lines 94 to 102):

```systemverilog
// Inputs and out hold 4x8 (INT8), 2x16 (INT16) or 1x32 (INT32) bit lanes; acc lanes are twice
// as wide. Lane k of a w-bit split is bits [w*k +: w].
logic [`PE_ACCUMULATION_BITWIDTH-1:0] acc, acc_next;
logic [`PE_OUTPUT_BITWIDTH-1:0]       out, out_next;

assign vector_output = out;
```

```systemverilog
always_ff @(posedge clk, negedge rst_n) begin
    if (!rst_n) begin
        acc <= '0;
        out <= '0;
    end else begin
        acc <= acc_next;
        out <= out_next;
    end
end
```

(The comment is section 3's subject. In it, `*` is multiplication.)

Apply lecture 02's register rule. Two names are on the left of `<=`: `acc` and
`out`. The macros are 64 and 32 (lecture 01's table). So one PE has **96
flip-flops**: a 64-bit register `acc`, the accumulator, and a 32-bit register
`out`. There are no others in the file.

What is wired to each D? Just a name: `acc_next` and `out_next`, two ordinary
wires. The ending `_next` is a habit that means "the value this register takes
at the next rising edge". This is the **next-value style**: the `always_ff`
only copies, and an `always_comb` does all the deciding. Lectures 02 and 04
wrote the deciding inside the `always_ff`. The hardware is the same kind either
way: logic, then a register.

![A box labelled always_comb with inputs pe_inst, pe_inst_valid, vector_input, matrix_input, acc and out, and outputs acc_next and out_next. acc_next, 64 bits, goes to D of the register acc. out_next, 32 bits, goes to D of the register out. Each Q loops back into the box, acc as a 64-bit bus and out as a 32-bit bus; the Q of out is also the port vector_output. pe_inst is a 9-bit bus, vector_input and matrix_input are 32-bit buses, and pe_inst_valid and clk are single wires. Below: the code. Tag 1: the only registers, acc with 64 flip-flops and out with 32. Tag 2: one always_comb makes both D inputs. Tag 3: Q loops back, the next value is worked out from the present one. Tag 4: the output port is the out register's Q.](fig/06/pe-shape.svg)

`assign vector_output = out;` makes the output port the Q of `out`: the 32 bits
each PE contributes to `output_data` (lecture 05). Everything else in this
lecture is the inside of that one `always_comb` box.

## 2. Start with "keep": default assignments

The `always_comb` opens like this (lines 44 to 46):

```systemverilog
always_comb begin
    acc_next = acc;
    out_next = out;
```

Lecture 03's rule for `always_comb` is that every name must be given a value
whichever way the `if`s and `case`s go. One tidy way to obey it is to give
every name a value first. That first value is a **default**, and later lines
may replace it. The rule that makes this work:

**Inside one `always_comb`, when the same name is assigned more than once, the
last assignment that applies wins.**

A small example:

```systemverilog
always_comb begin
  y = a;
  if (sel) y = b;
end
```

When `sel` is 0 only the first line applies, so `y` is `a`. When `sel` is 1 the
second line wins, so `y` is `b`. That is a 2-to-1 MUX, the same hardware as
`assign y = sel ? b : a;`. Two assignments to one name do not put two values on
one wire. They make a MUX.

In your PE the defaults are `acc` and `out` themselves. So unless a later line
says otherwise, each register takes its own value back at the next edge. That
is lecture 02's "keep". A later line may also replace only a slice:
`acc_next[31:0] = ...` replaces 32 of the 64 bits, and the other 32 stay at the
default.

## 3. Lanes are slices

The 32-bit inputs, the 32-bit `out` and the 64-bit `acc` are each cut into
lanes. How many depends on the mode. Nothing is cut physically: a lane is a
slice, and a slice is free wiring (lecture 01).

![Two groups of three bars, each box labelled with its index k. First group, the 32-bit buses vector_input, matrix_input and out. INT8: k = 3, 2, 1, 0 are bits 31 to 24, 23 to 16, 15 to 8, 7 to 0. INT16: k = 1 is bits 31 to 16, k = 0 is bits 15 to 0. INT32: k = 0 is all 32 bits. Second group, acc, 64 bits, each lane twice as wide. INT8: k = 3, 2, 1, 0 are bits 63 to 48, 47 to 32, 31 to 16, 15 to 0. INT16: k = 1 is bits 63 to 32, k = 0 is bits 31 to 0. INT32: k = 0 is all 64 bits. k counts from the right. The INT16 rows are blue: the cut used by the recorded run.](fig/06/lanes.svg)

The file's comment gives the rule: the lane with index *k* of a *w*-bit cut is
bits `[w*k +: w]`, lecture 05's slice. Here `*` multiplies two constants while
the code is being read, so it costs nothing: `16*k` with *k* = 1 is just the
number 16. In INT16 mode, slice *k* of `matrix_input` is
`matrix_input[16*k +: 16]`, and slice *k* of `acc` is `acc[32*k +: 32]`. The
accumulator's slices are twice as wide because a product needs twice the bits
(lecture 00, section 5).

**Careful: *k* counts from the right.** Lecture 00 numbered the chip's lanes
from the left, starting with the tile's first row, and "lane 0", "lane 1" keep
that meaning in this course. The code's *k* runs the other way: inside one PE
the leftmost lane has the highest *k*. From here on a lane is named by its row
or by its *k*. In the recorded run (2 PEs, INT16), PE 0 has:

| lecture 00 called it | row of the answer | *k* in the code | input bits | `acc` bits |
|---|---|---|---|---|
| lane 0 | row 0 | 1 | `[31:16]` | `[63:32]` |
| lane 1 | row 1 | 0 | `[15:0]` | `[31:0]` |

Here are PE 0's three buses during cycle 10 of the recorded run. (An underscore
inside a number, as in `32'hFFFF_0002`, is only there to make it readable. It
adds no wire.)

| bus | bits | *k* = 1 (row 0) | *k* = 0 (row 1) |
|---|---|---|---|
| `matrix_input` | `32'hFFFF_0002` | `FFFF` = −1 | `0002` = 2 |
| `vector_input` | `32'h0003_0003` | `0003` = 3 | `0003` = 3 |
| `acc` | `64'h0000_0000_0000_0006` | `0000_0000` = 0 | `0000_0006` = 6 |

Check them against lecture 00. Cycle 10 is the third MAC of tile 0. MEM0
address 2 holds −1 for row 0 and 2 for row 1. The vector element is v[2] = 3,
and the buffer has put it in both halves (lecture 03). The accumulators hold
the running sums after two columns, 0 and 6.

The 64 flip-flops of `acc` are the same 64 in every mode. The mode only decides
which arithmetic is wired in front of them.

## 4. `for` inside `always_comb`: the same line, several times

Lecture 05 used `for` inside a `generate` to make copies of an instance. A
`for` can also sit inside an `always_comb`, where it makes copies of an
assignment:

```systemverilog
logic [31:0] y, a, b;

always_comb begin
  for (int k = 0; k < 2; k++)
    y[16*k +: 16] = a[16*k +: 16] + b[16*k +: 16];
end
```

This is exactly the same as writing the line out once for each value of *k*:

```systemverilog
always_comb begin
  y[15:0]  = a[15:0]  + b[15:0];
  y[31:16] = a[31:16] + b[31:16];
end
```

Two 16-bit adders, side by side, both working all the time. `int k` declares a
counter that exists only while the code is being turned into hardware. `k` is
never a wire. `k++` adds 1 to it, as in lecture 05.

**A `for` in RTL is not a loop in time.** Nothing here takes two cycles. It is
a way to draw the same hardware several times without typing it several times.

## 5. Bits don't know their sign

Take the 16 bits `FFFF`. As an ordinary (unsigned) number they are 65,535. As a
two's-complement number they are −1. The wires are identical, and a 16-bit
adder gives the right 16 bits for both readings.

It starts to matter the moment a number is made **wider**. A 16-bit number
that must become 32 bits needs 16 new upper bits. What goes in them?

| reading | new upper bits | name | `FFFF` becomes | value |
|---|---|---|---|---|
| unsigned | zeros | **zero extension** | `0000_FFFF` | 65,535 |
| two's complement | copies of the top bit | **sign extension** | `FFFF_FFFF` | −1 |

The top bit of a two's-complement number is its **sign bit**: 1 for negative.
Copying it leftward keeps the value. Either kind of extension is free: the new
bits are wires tied to 0, or wires tied to the old top bit.

In RTL a bus is unsigned unless the code says otherwise. Three spellings say
otherwise:

- `$signed(x)` means "the same wires as `x`, read as two's complement". It
  makes no hardware. It only changes how `x` is widened and compared.
- `16'sd127` is a **signed literal**: the `s` after the apostrophe marks the
  constant as two's complement. `16'd127` is the same bits, unsigned.
- `logic signed [63:0] x;` declares a bus that is signed wherever it is used.

To widen on purpose, write the new width, an apostrophe and parentheses. This
is a **cast**:

```systemverilog
assign u = 32'(m);            // m is unsigned:  zero-extended.  16'hFFFF -> 32'h0000_FFFF
assign s = 32'($signed(m));   // signed:         sign-extended.  16'hFFFF -> 32'hFFFF_FFFF
```

A cast keeps the signedness of what is inside it: it sign-extends only if that
is signed. So your code always writes `32'($signed(...))`. A cast to a
narrower width keeps the low bits and drops the rest: `16'(x)` of a 32-bit `x`
is `x[15:0]`.

Usually the widening happens without a cast, by this rule:

**Before a `+` or a `*` on the right of an assignment is worked out, its
operands are widened to the widest of those operands and the left-hand side.
If every operand is signed, they are sign-extended. If even one is unsigned,
all of them are zero-extended.**

The second half is why your code puts `$signed` on every operand. One forgotten
`$signed` turns the whole line unsigned. (Check-yourself question 4 does it to
your MAC.)

A comparison is sized by its own two operands, and it is signed only if both
sides are. Is `FFFF` less than 5? As −1, yes. As 65,535, no.

## 6. The multiplier, and one MAC lane

`*` between two signals is a real multiplier: lecture 00's MUL block. It is the
first operator in the course that is expensive. Multiplying two *n*-bit numbers
means adding up *n* shifted rows of *n* bits, the way you do it by hand, so a
multiplier is far bigger and slower than one adder, and it grows with the
**square** of the width:

| multiplier | rough size (rows × bits) |
|---|---|
| 8 × 8 | 64 |
| 16 × 16 | 256 |
| 32 × 32 | 1,024 |

(A rough scale, not an area.)

Now your code. This is MAC in INT16 mode, lines 62 to 64:

```systemverilog
`MODE_INT16: for (int k = 0; k < 2; k++)
                 acc_next[32*k +: 32] = $signed(acc[32*k +: 32])
                                      + $signed(vector_input[16*k +: 16]) * $signed(matrix_input[16*k +: 16]);
```

Read it with the last three sections.

1. `` `MODE_INT16: `` is a label of a `case` on `pe_inst.mode` (section 7).
2. The `for` makes two copies of the statement, one per lane.
3. The left-hand side is one lane's 32-bit slice of `acc_next`.
4. The right-hand side has three operands: a 32-bit slice of `acc`, and 16-bit
   slices of `vector_input` and `matrix_input`. All three are `$signed`, so
   the two 16-bit ones are sign-extended to 32 bits.
5. `*` then `+`: multiply, then add the product to the accumulator.

So one copy is a multiplier with two 16-bit inputs and a 32-bit product, and a
32-bit adder. At the next edge 32 of `acc`'s flip-flops take the result.

> **✏️ Sketch 1 ★ / ✍️ Write 1: one MAC lane.** Draw the MUL, the ADD, the MUX
> and the REG 32, with the wire from Q back to the adder. Copy the three lines
> beside it. Arrows: MUL → `*`; ADD → `+`; the input slices → `[16*k +: 16]`;
> the REG → `acc <= acc_next`.

![The 16-bit slices of vector_input and matrix_input enter a block MUL. Its 32-bit output enters a block ADD, whose other input is the lane's 32-bit slice of acc, looped back. ADD's output goes to the input named MAC of a five-input MUX. The other inputs, each 32 bits wide like the first, are CLR, fed by 0; PASS, section 9; RND, section 10; and keep, the acc slice looped back. The select is pe_inst and pe_inst_valid, 9 wires plus 1. The MUX output goes to D of a REG 32 whose Q is the lane's slice of acc. Tag 1: star is the multiplier. Tag 2: plus is the adder. Tag 3: the slices of each input. Tag 4: the if and case around the line are the MUX, and its output is acc_next. Tag 5: these 32 flip-flops are half of the acc register.](fig/06/map-mac-lane.svg)

The MUX in the drawing is the subject of the next section. First, the lane with
real numbers. This is PE 0's row-0 lane (*k* = 1) in the recorded run:

| cycle | `pe_inst` | matrix element | vector element | product | `acc` | `acc_next` |
|---|---|---|---|---|---|---|
| 8 | MAC | 1 | 2 | 2 | 0 | 2 |
| 9 | MAC | 2 | −1 | −2 | 2 | 0 |
| 10 | MAC | −1 | 3 | −3 | 0 | −3 |
| 11 | OUT | | | | −3 | −3 |

In each MAC row, `acc_next` is `acc` plus the product. And each row's `acc` is
the row above's `acc_next`: that step down the table is the register. The sums
2, 0, −3 are lecture 00's hand calculation for row 0.

Cycle 10 shows why the signs matter. The matrix element is `FFFF` and the
vector element is `0003`:

| if the operands are | they widen to | product (32 bits) | value |
|---|---|---|---|
| signed (your code) | `FFFF_FFFF` × `0000_0003` | `FFFF_FFFD` | −3 |
| unsigned | `0000_FFFF` × `0000_0003` | `0002_FFFD` | 196,605 |

The low 16 bits agree. The upper 16 don't, and the accumulator keeps all 32.

The other two modes are the same line with other widths. INT8 (lines 59 to 61)
makes four copies, each an 8 × 8 multiplier with a 16-bit product and a 16-bit
adder. INT32 (line 65) needs no `for` and no slices, because the one lane is
the whole bus: a 32 × 32 multiplier with a 64-bit product and a 64-bit adder.

## 7. The op `case`: one big MUX in front of each register

Here is the whole `always_comb`, lines 44 to 92, as an outline. Each row is one
branch.

| lines | when | `acc_next` is | `out_next` is |
|---|---|---|---|
| 45–46 | otherwise (the defaults) | `acc` | `out` |
| 47–55 | valid, and opcode is 1: **RND** | each lane, rounded (section 10) | default |
| 56–91 | valid, and opcode is 0: look at `value` | | |
| 58–67 | · value 0: **MAC** | each lane + its product | default |
| 68–78 | · value 2: **OUT** | default | each lane, clamped (section 8) |
| 79–84 | · value 3: **PASS** | the vector lanes, sign-extended (section 9) | default |
| 85–88 | · value 4: **CLR** | 0 | 0 |
| 89 | · any other value (1 is **NOP**) | default | default |

"Valid" is `pe_inst_valid`. The opcode and value numbers are lecture 01's. The
skeleton that makes those rows, with the bodies left out:

```systemverilog
if (pe_inst_valid && pe_inst.opcode == `PE_RND_OPCODE) begin
    // RND: lines 48 to 55
end else if (pe_inst_valid && pe_inst.opcode == `PE_MAC_OPCODE) begin
    case (pe_inst.value)
        `PE_MAC_VALUE:  begin end    // MAC: lines 58 to 67
        `PE_OUT_VALUE:  begin end    // OUT: lines 68 to 78
        `PE_PASS_VALUE: begin end    // PASS: lines 79 to 84
        `PE_CLR_VALUE:  begin end    // CLR: lines 85 to 88
        default: ;                   // NOP: line 89
    endcase
end
```

(Each empty `begin end` stands for a body this outline leaves out.) Three small
new things.

- **`default:`** as a `case` label means "any value not listed above". It
  catches value 1 (NOP) and the 27 values that mean nothing.
- **A lone `;`** is an empty statement: do nothing. So `default: ;` leaves the
  defaults of section 2 standing. That is NOP: both registers keep.
- In `pe_inst_valid && pe_inst.opcode == ...` the `==` is worked out first,
  then the `&&`.

The `if` … `else if` is lecture 04's chain: the first true condition wins. If
neither is true (not valid, or an opcode of 2 or 3, which mean nothing) the
defaults stand. Inside the MAC, OUT and PASS branches a second `case`, on
`pe_inst.mode`, picks the 4-lane, 2-lane or 1-lane version. Each ends with its
own `default: ;` for mode 3, which doesn't exist.

**As hardware, all of this is one wide MUX in front of each register.** For
each bit of `acc_next` it chooses among five things: `acc` (keep), the rounded
lane, the MAC sum of whichever lane that bit belongs to in the current mode,
the sign-extended vector, and 0. The select is worked out from `pe_inst_valid`
and the nine bits of `pe_inst`. Every one of those five values is computed all
the time, in every cycle. The MUX only picks which one the register sees.

That is what "the controller controls the datapath" means in wires: `pe_inst`
is the select of the PE's MUXes.

One detail lecture 00 skipped: CLR clears `out` as well as `acc` (lines 85
to 88). That is what lecture 05 left open: tile 1's CLR reaches the PEs in
cycle 13, so `out`, and with it `output_data`, is back to zeros in cycle 14.

## 8. OUT: clamping

OUT copies each accumulator lane into the lane's half-as-wide output, clamping
it if it doesn't fit (lecture 00, section 5). INT16 is lines 72 to 74:

```systemverilog
`MODE_INT16: for (int k = 0; k < 2; k++)
                 out_next[16*k +: 16] = ($signed(acc[32*k +: 32]) >  32'sd32767) ? 16'h7fff :
                                        ($signed(acc[32*k +: 32]) < -32'sd32768) ? 16'h8000 : acc[32*k +: 16];
```

What is new here is small:

- `>` is "greater than", the mirror image of `<`. Each is a **comparator**: a
  block like EQ whose output is one bit. Because both sides are signed
  (`$signed` on the left, a signed literal on the right) it compares
  two's-complement values.
- A `-` in front of a literal negates it: `-32'sd32768` is −32,768.
- Two `? :` in a row are two MUXes in a chain. Read top to bottom, the first
  true test wins.
- `16'h7fff` is 32,767, the largest 16-bit two's-complement value. `16'h8000`
  is −32,768, the most negative.
- `acc[32*k +: 16]` is the low 16 bits of the 32-bit lane.

![The lane's 32-bit slice of acc goes to a block GT, compared with 32767, and to a block LT, compared with minus 32768. An inner 2-to-1 MUX chooses between the low 16 bits of the lane, input 0, and the constant 16'h8000, input 1; its select is LT. An outer 2-to-1 MUX chooses between the inner MUX, input 0, and the constant 16'h7fff, input 1; its select is GT. Its output is the lane's slice of out_next, 16 bits. The two constants at the comparators are 32-bit buses and everything that enters or leaves the MUXes is a 16-bit bus; only the outputs of GT and LT are single wires. Tag 1: too big? GT and the outer MUX. Tag 2: too negative? LT and the inner MUX. Tag 3: otherwise the lane's low 16 bits, unchanged.](fig/06/map-clamp.svg)

In the recorded run, cycle 11 carries OUT. PE 0's accumulators hold −3 (row 0)
and 12 (row 1). Neither test is true, so `out_next` is the two low halves,
`FFFD` and `000C`, side by side: `32'hFFFD_000C`. At the next edge `out` takes
it, and in cycle 12 `vector_output` carries −3 and 12: rows 0 and 1 of the
answer, on their way to MEM2.

INT8 (lines 69 to 71) and INT32 (lines 75 and 76) are the same shape with
other widths and limits. Count the hardware: one clamp per lane, so 4 + 2 + 1 =
7 clamps, each two comparators and two MUXes. (The example never clamps. The
optional section at the end has a run that does.)

## 9. PASS

PASS loads the accumulator from the vector input instead of adding to it.
Lines 79 to 84:

```systemverilog
`PE_PASS_VALUE: case (pe_inst.mode)    // sign-extend the vector lanes into acc
    `MODE_INT8:  for (int k = 0; k < 4; k++) acc_next[16*k +: 16] = 16'($signed(vector_input[8*k +: 8]));
    `MODE_INT16: for (int k = 0; k < 2; k++) acc_next[32*k +: 32] = 32'($signed(vector_input[16*k +: 16]));
    `MODE_INT32: acc_next = 64'($signed(vector_input));
    default: ;
endcase
```

Every piece is from sections 4 and 5. `32'($signed(vector_input[16*k +: 16]))`
is one lane's slice of the vector input, read as two's complement and cast to
32 bits: so sign-extended. As hardware PASS is nearly free: sign extension is
wiring, and the only cost is one more input on the MUX in front of `acc`.

**The official matrix-multiply programs never use PASS.** It is in the file
because the staff's Python model of the PE (Part 1) has it, and your design has
to match that model. The repo's `make pe-unit` check runs your PE by itself
against that model, PASS and RND included.

## 10. `function`, and RND

The last operation is RND. It divides every accumulator lane by 2<sup>s</sup>,
where *s* is the instruction's `value` field (0 to 31), and rounds to the
nearest whole number. A result exactly halfway between two whole numbers goes
to the even one.

The rounding is the same recipe for a 16-bit, a 32-bit and a 64-bit lane, so
the code writes it once, as a **function**: a named piece of combinational
logic that can be used in several places. Here it is, lines 32 to 42. You only
need its outline now. What the five lines in its middle do is explained in the
optional section at the end.

```systemverilog
// x / 2^s rounded to nearest, ties to even (same steps as _handle_rnd in the Python simulator)
function automatic logic [63:0] round_lane(input logic signed [63:0] x, input logic [4:0] s);
    logic signed [63:0] q;
    logic        [63:0] d, r;
    q = x >>> s;            // floor(x / 2^s)
    d = 64'd1 << s;         // 2^s
    r = x & (d - 64'd1);    // x mod 2^s
    if ((2 * r > d) || ((2 * r == d) && q[0]))
        q = q + 64'sd1;
    round_lane = q;
endfunction
```

How to read a function:

- **The first line** gives its name (`round_lane`), the width of its result
  (64 bits) and its inputs: `x`, 64 bits and signed, and `s`, 5 bits.
  `automatic` is the usual, safe spelling for a function used as hardware:
  each use gets its own private `q`, `d` and `r`. Read past it.
- **The names declared inside** are wires that exist only inside the function.
- **The body** is assignments with `=`, read top to bottom, with section 2's
  rule that the last one that applies wins.
- **Assigning to the function's own name** (`round_lane = q;`) sets the result.
- **Using it** looks like `round_lane(a, b)`. Each place the code uses it gets
  its own complete copy of the hardware inside. A function is like a small
  module with inputs, one result, no clock and no registers.

The hardware inside one copy: a **shifter** (a block that slides a number's
bits sideways by a number of places that is itself a signal, built from layers
of MUXes), a comparison, and an adder that adds 1.

RND (lines 47 to 55) uses the function once per lane: 4 times in INT8, 2 in
INT16 and 1 in INT32. So one PE holds **seven copies of `round_lane`**. **The
official programs never select RND**, so in the three tests those seven copies
never produce a value that is used.

## 11. Now read your code

You have now read every line of `processing_element.sv`. Lines 1 and 3 to 21
are the `` `include `` and the port list (lecture 01). Lines 25 to 30 and 94
to 102 are section 1: the 96 flip-flops. Lines 32 to 42 are the function, which
is no hardware by itself. Lines 44 to 92 are the `always_comb` of section 7's
outline.

The multipliers and adders, one line of code each:

| mode | lines | lanes | each lane's multiplier | each lane's adder |
|---|---|---|---|---|
| INT8 | 59–61 | 4 | 8 × 8, 16-bit product | 16 bits |
| INT16 | 62–64 | 2 | 16 × 16, 32-bit product | 32 bits |
| INT32 | 65 | 1 | 32 × 32, 64-bit product | 64 bits |

**Seven multipliers and seven adders per PE, as written.** With 16 PEs the
chip's RTL describes 112 multipliers and 1,536 PE flip-flops. (Synthesis is the
step where a tool turns this RTL into real gates. That tool is allowed to merge
or reshape operators as long as the behaviour is the same. Lecture 07 looks at
what it built. This lecture counts what the code asks for.)

> **✏️ Sketch 2 ★: the whole PE.** Draw the seven lane boxes, the MUX, `acc`,
> the clamp and `out`. Mark which boxes the INT16 run uses.

![The whole PE. One vertical line carries the inputs vector_input and matrix_input; a second carries acc, looping back. Both feed seven stacked boxes: four small ones, INT8 with k = 3 to 0, each MUL 8 by 8 and ADD 16; two medium ones in blue, INT16 with k = 1 and 0, each MUL 16 by 16 and ADD 32; one large one, INT32, MUL 32 by 32 and ADD 64. Below them, in grey: PASS, fed by vector_input only, sign-extended, wires; and RND, round_lane, 7 copies, fed by acc. All nine feed one tall MUX, op and mode choose, whose output acc_next goes to the acc register. From acc, downward: OUT clamp, 7 copies; a small MUX; the out register, whose output is vector_output. Every line has a slash and its width. A lane box takes its slice of both inputs, 2 times 8, 2 times 16 or 2 times 32 bits, and its slice of acc, 16, 32 or 64 bits, and sends a result as wide as that acc slice to the MUX. PASS takes the 32 bits of vector_input and RND the 64 bits of acc; each sends three 64-bit results, one per mode. acc_next and acc are 64 bits, the clamps send three 32-bit results, and out_next and vector_output are 32 bits. Blue: the two lanes that do useful work in the recorded INT16 run. Grey: hardware the official programs never select.](fig/06/pe-whole.svg)

And here is PE 0 through tile 0 of the recorded run. Each pair is "row 0,
row 1", which is *k* = 1 then *k* = 0, the order the bits sit on the bus.

![Timing diagram, cycles 7 to 12; each pair is row 0, row 1. pe_inst: CLR, MAC, MAC, MAC, OUT, NOP. matrix_input in the three MAC cycles: 1, 3; then 2, 0; then minus 1, 2. vector_input in the same cycles: 2, 2; minus 1, minus 1; 3, 3. Both are hatched in cycles 7, 11 and 12: no operation uses them. acc_next: 0, 0; 2, 6; 0, 6; then minus 3, 12 from cycle 10 on. acc is the same sequence one cycle later. out_next becomes minus 3, 12 in cycle 11, and out in cycle 12.](fig/06/pe0-timing.svg)

In one cycle, the `_next` rows are what the `always_comb` works out. One cycle
later, each register shows its `_next` value. Hatched does not mean the wires
are quiet: the memories always put some word on the inputs, and in cycles 7, 11
and 12 nothing uses it.

## 12. What is expensive here

This section reads the drawing of section 11 for the three things Part 3's
figure of merit multiplies: time, area and power.

**Delay.** The clock can only be as fast as the slowest path from one register
to the next, and all three modes share one clock. There are two candidates for
the longest path through a PE:

- **MAC:** an input slice → the 32 × 32 multiplier → the 64-bit adder → the
  MUX → D of `acc`
- **RND:** `acc` → the shifter → the comparison → the add-1 → the MUX → D of
  `acc`

Which one the tool reports as the slowest is read from the timing report in
lecture 07. Either way, INT8 needs only an 8 × 8 multiply and a 16-bit add, and
still runs at the speed the slowest path allows.

**Area.** Using the rough multiplier sizes of section 6:

| mode | multipliers that do useful work | their rough size | share of the PE's 1,792 |
|---|---|---|---|
| INT8 | four 8 × 8 | 4 × 64 = 256 | 14% |
| INT16 | two 16 × 16 | 2 × 256 = 512 | 29% |
| INT32 | one 32 × 32 | 1,024 | 57% |

Whatever the mode, most of the multiplier hardware in the PE is not the
hardware that mode needs. The adders are the same story: 4 × 16 + 2 × 32 + 64 =
192 bits of adder are built, and in any one mode exactly 64 of those bits do
useful work.

Then there are the seven copies of `round_lane`. The staff ruled on Ed (post
262) that RND must stay in the design, and that "its hardware contributes to
the synthesized area and power" even though the three tests never run it. So in
Part 3 those seven copies are pure cost: they can be made cheaper, not deleted.

**Power.** A gate uses energy each time its output changes (EE 271's lectures).
Look at the left edge of the drawing: all seven multipliers are wired to the
same input bits, all the time. Nothing in front of them says "not your mode".
So whenever the inputs change, all seven work out a product, and the MUX keeps
only the current mode's: in an INT16 run it throws five of the seven away. In
cycle 10 of the recorded run, PE 0's 32 × 32 multiplier works out a 64-bit
product that nothing uses. The same happens in cycles 7, 11 and 12, when no MAC
is selected at all, and in the seven `round_lane` copies, whose input is `acc`
and so changes on every MAC.

So the Part 2 datapath is correct and simple to read, and it builds three
datapaths side by side where any one mode uses one. What to do about that is
Part 3.

## Optional: inside `round_lane`, and more on OUT

Nothing later depends on this section. Read it if you want to follow the
function line by line.

**The operators.** The middle of the function is lines 36 to 40:

```systemverilog
q = x >>> s;            // floor(x / 2^s)
d = 64'd1 << s;         // 2^s
r = x & (d - 64'd1);    // x mod 2^s
if ((2 * r > d) || ((2 * r == d) && q[0]))
    q = q + 64'sd1;
```

- `x >>> s` is **arithmetic shift right**. Every bit moves *s* places to the
  right. The *s* bits on the right fall off. The gap on the left is filled with
  copies of the sign bit, because `x` is signed. For a two's-complement number
  this is division by 2<sup>s</sup>, rounded down. (`floor` in the comment
  means "rounded down".)
- `64'd1 << s` is **shift left**: the number 1 moved *s* places left, which is
  2<sup>s</sup>.
- `d - 64'd1` is then *s* ones in a row, so `x & (d - 64'd1)` keeps the low *s*
  bits of `x`: exactly the bits that fell off. That is the remainder after
  dividing by 2<sup>s</sup>, which the comment calls `mod`.
- `2 * r` is a multiplication by the constant 2, which is a shift left by one
  place. That is wiring, not a multiplier.
- `q[0]` is the lowest bit of `q`. It is 1 when `q` is odd.

Shifting by a fixed amount is free: it is just which wire goes where. Shifting
by `s`, a signal, takes the shifter of section 10: one layer of MUXes for each
bit of `s`. Here that is 5 layers, each 64 MUXes wide.

**A walk through.** *x* = 22 and *s* = 2, which is 22 / 4 = 5.5:

| line | value | meaning |
|---|---|---|
| `q = x >>> s` | 5 | 22 is `10110`. Drop two bits: `101`. That is 5.5 rounded down. |
| `d = 64'd1 << s` | 4 | what we are dividing by |
| `r = x & (d - 64'd1)` | 2 | `10110 & 00011` = `10`: the remainder |
| `2 * r > d` | no | the remainder is not more than half |
| `2 * r == d` | yes | the remainder is exactly half: a tie |
| `q[0]` | 1 | 5 is odd, so the tie goes up to the even neighbour |
| `q = q + 64'sd1` | 6 | the result |

A negative one: *x* = −6 and *s* = 2, which is −1.5. −6 is `…11111010`.
`>>> 2` gives `…11111110`, which is −2. `& 00011` gives `10`, which is 2. Then
2·`r` = 4 = `d`: a tie. `q[0]` is 0, so −2 is even and the result stays −2.

I ran your `processing_element.sv` by itself in a small separate simulation. It
agrees on both, and gives 5 for 21 (5.25) and 6 for 23 (5.75).

**RND itself**, lines 47 to 55:

```systemverilog
if (pe_inst_valid && pe_inst.opcode == `PE_RND_OPCODE) begin
    case (pe_inst.mode)
        `MODE_INT8:  for (int k = 0; k < 4; k++)
                         acc_next[16*k +: 16] = 16'(round_lane(64'($signed(acc[16*k +: 16])), pe_inst.value));
        `MODE_INT16: for (int k = 0; k < 2; k++)
                         acc_next[32*k +: 32] = 32'(round_lane(64'($signed(acc[32*k +: 32])), pe_inst.value));
        `MODE_INT32: acc_next = round_lane(acc, pe_inst.value);
        default: ;
    endcase
```

Take the INT16 line from the inside out. `acc[32*k +: 32]` is the lane.
`64'($signed(...))` sign-extends it to the 64 bits the function wants.
`round_lane(..., pe_inst.value)` rounds it, with *s* taken from the
instruction. `32'(...)` keeps the low 32 bits of the result. In INT32 the lane
is all of `acc`, so it is passed straight in. (`x` is declared signed inside
the function, so no `$signed` is needed at the call.)

**More on OUT.** Why are the low 16 bits the right answer when the value fits?
A value between −32,768 and 32,767, held in 32 bits, has an upper half that is
all copies of its sign bit. It is a sign-extended 16-bit number. Dropping the
upper half undoes the extension and loses nothing.

And a run that does clamp, from the same simulation (lanes listed left to
right, as in lecture 05):

| mode | `acc` before OUT | `out` after |
|---|---|---|
| INT16 | 60,000 and −60,000 | 32,767 and −32,768 |
| INT8 | 300, −200, −5, 22 | 127, −128, −5, 22 |

## Check yourself

1. How many flip-flops are in one PE? Which line of the file would you point to
   to prove it?
2. In INT8 mode, which bits of `acc` are the lane with *k* = 2? Which bits of
   `matrix_input`?
3. Write this without the `for`:
   ```systemverilog
   for (int k = 0; k < 2; k++)
     acc_next[32*k +: 32] = 32'($signed(vector_input[16*k +: 16]));
   ```
4. Suppose line 64 lost one `$signed`, the one around `matrix_input[16*k +: 16]`.
   In cycle 10, what would the row-0 lane's `acc_next` be? What would OUT then
   put in `out`?
5. `pe_inst_valid` is 1, `pe_inst.opcode` is 0 and `pe_inst.value` is 9. What
   are `acc_next` and `out_next`? Which line decides?
6. In INT16 mode, which multipliers do useful work? What are the others doing?
   Name the two candidates for the longest path through a PE.
7. (Harder.) In cycle 19 of the recorded run the PEs receive a valid `pe_inst`
   whose nine bits are all 0. It comes from the padding instruction at the end
   of the program (lecture 05). PE 0 has `acc` = `64'h0000_0008_FFFF_FFFA`,
   `matrix_input` = `32'h0001_0003` and `vector_input` = `32'h0202_0202`. Which
   operation and mode is that? What is `acc` in cycle 20? Why is it harmless?
8. (Optional section.) An accumulator lane holds 13 and RND runs with *s* = 1.
   Walk through `round_lane`. Then do 15.

## Answers

1. 96: 64 for `acc` and 32 for `out`. Lines 99 and 100, the two `<=` in the
   `else` branch of the `always_ff`, with the widths from lines 27 and 28.
2. `acc[47:32]` (16 × 2 = 32, and 16 bits up from there). `matrix_input[23:16]`.
3. ```systemverilog
   acc_next[31:0]  = 32'($signed(vector_input[15:0]));
   acc_next[63:32] = 32'($signed(vector_input[31:16]));
   ```
   It is the INT16 line of PASS.
4. With one unsigned operand the whole right-hand side is unsigned, so all
   three operands are zero-extended. The matrix element `FFFF` becomes
   `0000_FFFF` = 65,535, times 3 is 196,605, plus the accumulator's 0:
   `acc_next` = `32'h0002_FFFD`. OUT then finds 196,605 > 32,767 and clamps:
   `out` gets 32,767 instead of −3.
5. `acc_next` is `acc` and `out_next` is `out`. Value 9 is not one of the four
   listed labels, so line 89, `default: ;`, applies. It does nothing, and the
   defaults of lines 45 and 46 stand.
6. The two 16 × 16 multipliers. The four 8 × 8 and the one 32 × 32 are
   multiplying the same input bits cut their own way, and the MUX ignores their
   sums. The candidates: MAC (an input slice, the 32 × 32 multiplier, the
   64-bit adder, the MUX in front of `acc`) and RND (`acc`, the shifter, the
   comparison, the add-1, the same MUX). The timing report says which is
   slower.
7. Opcode 0 with value 0 is MAC, and mode 0 is INT8. So `acc` is treated as
   four 16-bit lanes, left to right: `0000`, `0008`, `FFFF`, `FFFA`. The matrix
   bytes are `00`, `01`, `00`, `03` and the vector bytes are all `02`, so the
   products are 0, 2, 0 and 6. The lanes become `0000`, `000A`, `FFFF`,
   `0000`: `acc` = `64'h0000_000A_FFFF_0000`. It is harmless because the last
   WRITE has already stored the answer, and nothing reads `acc` after this.
8. 13 is `1101`. `q` = 13 >>> 1 = `110` = 6. `d` = 2. `r` = 13 & 1 = 1.
   2·`r` = 2 equals `d`: a tie. `q[0]` is 0 (6 is even), so `q` stays 6.
   For 15: `q` = 7, `r` = 1, a tie again, `q[0]` is 1 (7 is odd), so `q`
   becomes 8. 6.5 → 6 and 7.5 → 8: ties go to the even number.
