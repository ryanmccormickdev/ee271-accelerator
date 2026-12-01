# Lecture 03 · Memories and choosing

> **Level:** the buffer, complete
> **You arrive with:** registers, delay registers, reset (lecture 02) · memory, address, word, MEM0 / MEM1 / MEM2 (lecture 00) · structs and macros (lecture 01)
> **You leave with:** a memory as a box, the read rule, write enable, active-low controls · RTL: parameters `#(...)`, unconnected ports `.d()`, `always_comb`, `=`, `case`, replication `{4{x}}` · every line of `buffer.sv` and the staff's `vector_decoder`

## The problem

Lecture 02 ended with a question. The buffer keeps four registers that are all
"something about the buffer instruction, one cycle late". Why does it need
last cycle's copies?

Lecture 00 left another. The program asks for a vector *element* by number, and
"the chip works out which word and which half".

Both answers come from one fact about how a memory behaves in time. This
lecture states that fact, adds the small amount of RTL the buffer still needs,
and then reads `buffer.sv` from its first line to its last.

## 1. A memory as a box

Lecture 00 described a memory as a table: give it an **address**, get back a
**word**. In hardware it is a box with pins. (Section 2 explains the three in
the middle.)

![A box labelled memory. Left pins: a, the address, a bus of AW wires; d, data to write, a bus of DW wires; cen, one wire, 0 means the memory is on; gwen, one wire, 0 means write at this edge; wen, a bus of DW wires, per bit, 0 means write this bit; and a clock triangle fed by clk. Right pin: q, the word that was read, a bus of DW wires. Note: at each rising edge it looks at a; during the next cycle, q shows the word at that address.](fig/03/mem-box.svg)

Four of the pins are buses, so they have a slash. **`a` is not one wire.** An
address is a number, so `a` is as many wires as it takes to write the largest
address in binary; the figure calls that count `AW`, the address width. `d`,
`wen` and `q` are each as wide as one word, `DW` wires, the data width. `AW`
and `DW` are the names the staff's memory module gives these two counts, and
each memory in the chip has its own values for them (section 3 lists them:
MEM0 has a 16-bit `a` and a 512-bit `q`). `cen`, `gwen` and `clk` have no
slash: one wire each.

Like the flip-flop, it has a clock and a contract.

**The read rule: at each rising edge the memory looks at its address pin `a`.
During the cycle that follows, `q` shows the word stored at that address.**

So a memory answers one cycle late. Put an address on `a` in cycle 7, and the
word is on `q` in cycle 8. It behaves like a register whose D input is "the
word at address `a`".

Here is MEM0 in the recorded run. `a` is the address the instruction asks for.
"word 0" is the MEM0 word at address 0 from lecture 00's table, and so on.

![Timing diagram, cycles 7 to 11. The address a is 0 in cycle 7, 1 in cycle 8, 2 in cycle 9, 0 in cycles 10 and 11. The output q is word 0 in cycles 7 and 8, word 1 in cycle 9, word 2 in cycle 10, word 0 in cycle 11.](fig/03/read-timing.svg)

| cycle | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|
| `a` | 0 | 1 | 2 | 0 | 0 |
| `q` | word 0 | word 0 | word 1 | word 2 | word 0 |
| `q`, as four lanes | 1, 3, −2, 0 | 1, 3, −2, 0 | 2, 0, 1, −3 | −1, 2, 4, 1 | 1, 3, −2, 0 |

The bottom rows are the top row shifted right by one cycle, the same picture
as lecture 02's delay register. (In cycle 7, `q` already shows word 0 because
`a` was 0 in cycle 6 as well.)

**A memory is not made of your flip-flops.** MEM0 on the real chip holds
65,536 words of 512 bits: about 33 million bits. Built from flip-flops that
would be far too big, so a chip uses a dense pre-made block for it, called an
**SRAM**. The staff's file `array.sv` is a model of such a block for the
simulator. Don't read that file with the register rule; it is written in an
older style for simulation only. Treat the memory as a box that obeys the read
rule, and the write rule below.

## 2. Writing, and three controls

Writing uses two more pins: `d`, the data to store, and a control that says
"write now".

**The write rule: if writing is switched on at a rising edge, the word at
address `a` becomes the value on `d`.**

The staff's memory has three control pins. All three are **active-low**
(lecture 02): they mean "yes" when they are 0. Their names don't end in `_n`,
so you have to know it; the comments in `array.sv` say so.

| pin | bits | meaning when 0 |
|---|---|---|
| `cen` | 1 | the memory is on ("chip enable"). When it is 1 the memory does nothing. |
| `gwen` | 1 | write at this edge ("global write enable"). When it is 1 the memory only reads. |
| `wen` | `DW`, the same as `d` | bit i of `wen` is 0: bit i of the word takes `d[i]`. A 1 keeps that bit as it was. |

So a write needs `cen` = 0 and `gwen` = 0, and it changes exactly the bits
whose `wen` is 0. `a` picks *which word* is written; `wen` picks *which bits
of that word*. The two have nothing to do with each other: `wen` lines up
with `d`, wire for wire.

A small example, with an 8-bit memory. The word at address 5 is
`1010_1010`. A write arrives with `a` = 5, `d` = `1111_0000` and
`wen` = `0000_1111`. The top four bits have `wen` = 0, so they take `d`'s
`1111`. The bottom four have `wen` = 1, so they keep `1010`. The word becomes
`1111_1010`.

Your buffer never writes part of a word, so it ties `wen` to all 1s (never
write) or all 0s (write every bit) and uses `gwen` as the one write switch.

## 3. One module, many sizes: parameters

The chip has four memories of three different sizes, all made from the one
module `array`. A **parameter** is a number that is fixed when an instance is
made, written in `#( ... )` between the module name and the instance name.
Here is MEM0, `buffer.sv` lines 41 to 53:

```systemverilog
array #(
    .DW(`MEM0_BITWIDTH),
    .NW(`MEM0_DEPTH),
    .AW(`MEM0_ADDR_WIDTH)
) u_matrix_mem (
    .clk(clk),
    .cen('0),
    .wen('1),
    .gwen('1),
    .a(buf_inst.mema_offset),
    .d(),
    .q(matrix_data)
);
```

- `array` is the module. `u_matrix_mem` is the instance name. Between them,
  `#( ... )` sets three parameters, with the same `.name(value)` form as ports.
- `DW` is the data width in bits, `NW` is the number of words, `AW` is the
  number of address bits. The macros expand to 512, 65536 and 16. Sixteen
  address bits can name 2¹⁶ = 65,536 words, so `AW` and `NW` agree.
- Inside `array.sv` the pins are declared with the parameters, for example
  `input logic [AW-1:0] a` and `output logic [DW-1:0] q`. So this instance has
  a 16-bit `a` and a 512-bit `q`.
- `.d()` with empty parentheses means **nothing is connected** to that port.
  MEM0 is never written, so nothing ever looks at its write data, and the
  input can be left open.
- `.cen('0)`, `.wen('1)`, `.gwen('1)` tie the controls to constants: on, and
  never writing.

> **✏️ Sketch 1 / ✍️ Write 1: a memory instance.** Draw the box with its
> pins and copy the instance beside it. Arrows: the box's size → the three
> parameters; each wire → its `.pin(...)` line.

![Left: a box u_matrix_mem with pins a, d, cen, gwen, wen, a clock triangle and q. The 16-bit bus buf_inst.mema_offset enters a. Nothing is connected to d, which is 512 bits wide. The single wires cen and gwen are tied to 0 and 1, and the 512-bit wen to all 1s. The 512-bit output q is matrix_data. Right: the instance code. Tag 1: the parameters set the size, 512 bits wide, 65,536 words, 16 address bits. Tag 2: the address is the instruction's address a. Tag 3: empty parentheses leave the port unconnected. Tag 4: on, and never writing. Tag 5: q is the buffer's output port matrix_data.](fig/03/map-matrix-mem.svg)

The four memories:

| memory | instance | words | width | address bits |
|---|---|---|---|---|
| MEM0, the matrix | `u_matrix_mem` | 65,536 | 512 | 16 |
| MEM1, the vector | `u_vector_mem` | 16,384 | 32 | 14 |
| MEM2, the answer | `u_output_mem` | 65,536 | 512 | 16 |
| the program | `u_instruction_memory` (lecture 04) | 128 | 63 | 7 |

512 is 16 PEs × 32 bits. In the recorded example, with 2 PEs, MEM0 and MEM2
are 64 bits wide.

## 4. Reading MEM0, and why the PE half is late

Look at what is wired to MEM0. Its address is `buf_inst.mema_offset`, the
instruction's address *a*, straight from the wire. Its output is
`matrix_data`, which runs to the PEs.

Apply the read rule. A `READ` with address 0 is on `buf_inst` in cycle 7. The
memory looks at it at the edge that ends cycle 7. Word 0 is on `matrix_data`
in cycle 8.

**So data asked for in one cycle reaches the PEs in the next.** The PEs must
do their MAC in the cycle the data arrives, not the cycle it was asked for.
That is the whole reason the controller sends the PE half of each instruction
one cycle after the buffer half: lecture 02's ten flip-flops.

One more thing to notice. Nothing here checks that the instruction is a
`READ`. `cen` is tied to 0, so MEM0 reads every cycle, whatever the opcode. In
cycle 10 the instruction is a `NOP`, whose unused address field is 0, and the memory
dutifully reads word 0 (it shows up in cycle 11 in the table above). Nobody
uses it. The buffer only looks at the opcode to find a `WRITE`.

## 5. `always_comb` and `case`: choosing among many

The vector side needs to choose. A MEM1 word is always 32 bits, but a step
needs only **one** vector element, and in INT16 mode a word holds two of them
(its 16-bit **halves**: the right half is bits 15 to 0, the left half bits
31 to 16), in INT8 mode four (its four 8-bit
**bytes**). So after the read, the buffer has to pick the one element this
step asked for. (The matrix side never chooses: MEM0 is laid out so that one
word is exactly what every lane needs for one step, lecture 00 section 3.
Section 7 works through the vector side in full.)

You can write a choice with `? :`, but for more than two options there is a
clearer form. It needs two new pieces of syntax.

```systemverilog
logic [1:0] sel;
logic [7:0] a, b, c, d, y;

always_comb begin
  case (sel)
    2'd0: y = a;
    2'd1: y = b;
    2'd2: y = c;
    2'd3: y = d;
  endcase
end
```

- `always_comb` means "always combinational". The block describes gates and
  wires: no clock, no flip-flops. It is another way to write what `assign`
  writes, and it exists because `if`, `else` and `case` can't go in an
  `assign`; they are written inside `always` blocks.
- Inside `always_comb` you assign with plain `=`.
- `case (sel)` compares `sel` with each label in turn. The line whose label
  matches is the one that applies. `endcase` closes it.

**The wire rule: every name on the left of `=` inside an `always_comb` is a
wire driven by logic. No flip-flop is made.**

Compare with lecture 02's register rule. `<=` inside `always_ff` makes
registers. `=` inside `always_comb` makes wires.

In hardware, a `case` is a MUX with one input per label, and the case
expression is its select:

![Left: a 4-to-1 MUX with inputs 0 to 3 fed by the 8-bit buses a, b, c, d, select fed by the 2-bit bus sel, and an 8-bit output y. Right: the always_comb block with a case on sel. Tag 1: always_comb and the equals sign make y a wire, not a register. Tag 2: each label is one input of the MUX. Tag 3: the case expression is the select.](fig/03/map-case.svg)

Two details you will meet in real code:

- A branch that does more than one thing wraps them in `begin` … `end`, and a
  branch may contain another `case`. That is a MUX whose input comes from
  another MUX.
- A wire has no memory, so an `always_comb` should give each of its outputs a
  value on every path. If some path leaves an output out, the **synthesis
  tool** (the program that turns RTL into gates) has to add something that
  remembers the old value. That something is called a **latch**, and it is
  almost never what the designer meant.

## 6. Copies side by side: `{4{x}}`

You know concatenation: `{a, b}` is `a`'s wires followed by `b`'s. One more
form:

```systemverilog
{4{x}}     // the same as {x, x, x, x}
```

A number, then the thing to copy in its own braces. If `x` is 8 bits,
`{4{x}}` is 32 bits: the same byte four times. This is **replication**. It
costs no gates. It is one set of wires fanned out to four places.

## 7. Which word, which part: the vector side

MEM1 words are 32 bits. In INT16 mode one word holds two elements; in INT8
mode, four; in INT32 mode, one. The instruction gives an element number *b*
(`memb_offset`), and the buffer has to turn it into a word address plus "which
part of that word".

Take INT16. Elements 0 and 1 are in word 0, elements 2 and 3 in word 1,
elements 4 and 5 in word 2. So the word address is *b* divided by 2, and the
remainder says which half. "Left" and "right" mean what lecture 00 said: the
right half is the low bits, 15 down to 0, and the left half is the high bits,
31 down to 16. The first element of a word is in the right half. In binary
finding the word and the half needs no divider: **dropping the
lowest bit of a number divides it by 2, and the bit you dropped is the
remainder.** (The same way dropping the last digit of 137 gives 13, with 7
left over, in base ten.)

| element *b* | in binary | word address (drop the lowest bit) | lowest bit | which half |
|---|---|---|---|---|
| 0 | 00 | 0 | 0 | right, bits 15 to 0 |
| 1 | 01 | 0 | 1 | left, bits 31 to 16 |
| 2 | 10 | 1 | 0 | right, bits 15 to 0 |

The lowest bit is 0 for the right half because the right half comes first:
lowest bit 0 means "the first element of its word". Check it against lecture
00's MEM1 table: v[0] is the right half of word 0, v[1] the left half of word
0, v[2] the right half of word 1.

The other two modes work the same way:

| mode | elements per word | word address | which part |
|---|---|---|---|
| INT8 | 4 | *b* without its lowest 2 bits, `b[15:2]` | the lowest 2 bits, `b[1:0]`: byte 0 (rightmost) to byte 3 |
| INT16 | 2 | *b* without its lowest bit, `b[14:1]` | the lowest bit, `b[0]`: 0 is the right half (bits 15 to 0), 1 the left (31 to 16) |
| INT32 | 1 | `b[13:0]` | the whole word |

Each address slice is 14 bits, because MEM1's address is 14 bits.

The staff wrote this as a module, `vector_decoder`, at the bottom of
`defines.sv`. Two of its inputs are element numbers, and the names tell them
apart:

- `addr_from_controller` is **this cycle's** element number, straight from the
  instruction on `buf_inst`.
- `addr_from_controller_reg` is **last cycle's** element number. The `_reg`
  ending is a naming habit: it means "this is the output of a register", so it
  is the same signal one clock edge late. In `buffer.sv` it is `memb_q`.

The end of this section says why the module needs both. You can now read all
of it:

```systemverilog
module vector_decoder (
    input  logic [`MEM1_BITWIDTH-1:0]            data_from_mem,
    input  logic [`BUF_MEMB_OFFSET_BITWIDTH-1:0] addr_from_controller,
    input  logic [`BUF_MEMB_OFFSET_BITWIDTH-1:0] addr_from_controller_reg,
    input  logic [`BUF_MODE_BITWIDTH-1:0]        mode,
    output logic [`MEM1_BITWIDTH-1:0]            data_to_pe,
    output logic [`MEM1_ADDR_WIDTH-1:0]          addr_to_mem
);
    always_comb begin
        case (mode)
            `MODE_INT8: begin
                addr_to_mem = addr_from_controller[`BUF_MEMB_OFFSET_BITWIDTH-1:2];
                case (addr_from_controller_reg[1:0])
                    2'd0: data_to_pe = {4{data_from_mem[7:0]}};
                    2'd1: data_to_pe = {4{data_from_mem[15:8]}};
                    2'd2: data_to_pe = {4{data_from_mem[23:16]}};
                    2'd3: data_to_pe = {4{data_from_mem[31:24]}};
                endcase
            end
            `MODE_INT16: begin
                addr_to_mem = addr_from_controller[`BUF_MEMB_OFFSET_BITWIDTH-2:1];
                case (addr_from_controller_reg[0:0])
                    1'd0: data_to_pe = {2{data_from_mem[15:0]}};
                    1'd1: data_to_pe = {2{data_from_mem[31:16]}};
                endcase
            end
            `MODE_INT32: begin
                addr_to_mem = addr_from_controller[`BUF_MEMB_OFFSET_BITWIDTH-3:0];
                data_to_pe = data_from_mem;
            end
        endcase
    end
endmodule
```

Read it with the wire rule. Two names are on the left of `=`: `addr_to_mem`
and `data_to_pe`. Both are wires, and the module is really two separate pieces
of logic that share a `case (mode)`.

- **The address side** makes `addr_to_mem` from `addr_from_controller`. It is
  a 3-input MUX, selected by `mode`, whose inputs are three slices of the
  element number: `[15:2]`, `[14:1]`, `[13:0]`. (With
  `` `BUF_MEMB_OFFSET_BITWIDTH `` being 16, the three macro expressions are
  15, 14 and 13.) Slices are free, so the address side is one MUX.
- **The data side** makes `data_to_pe` from `data_from_mem`, a word that came
  out of MEM1. In INT8 mode an inner `case` picks one of the word's four
  bytes and copies it four times. In INT16 mode it picks one of the two
  halves and copies it twice. In INT32 mode it passes the whole word. The
  inner `case` is selected by the low bits of `addr_from_controller_reg`.
  (`[0:0]` is a one-bit slice: the same wire as `[0]`.)

**Why one module holds two jobs from different cycles.** The module has no
clock, only `always_comb`, so it doesn't belong to any cycle. It is a box of
gates: whatever you wire into it, it answers right away. Which cycle a side
works in is decided by what gets wired in, not by the module itself.

The staff put both sides in one module because they answer two halves of one
question. Element *b* is in word "*b* divided by the elements per word" (the
address side) at position "the remainder" (the data side). Both depend on the
mode in the same way, so the packing rule lives in one place. But the answer
to the first half is needed before the read and the second half after it, so
`buffer.sv` makes two copies of the module and uses one side of each:

| | address side | data side |
|---|---|---|
| question | which word? | which part of that word? |
| reads | the high bits of `addr_from_controller` | the low bits of `addr_from_controller_reg`, and `data_from_mem` |
| makes | `addr_to_mem`, MEM1's address | `data_to_pe`, the vector element for the PEs |
| works in | the `READ`'s cycle | one cycle later, when the word arrives |
| the copy that uses it | `u_addr_dec` | `u_data_dec` |

In each copy, the unused side's inputs are tied to 0 and its output goes
nowhere. Synthesis deletes logic whose output goes nowhere, so the unused
side costs nothing.

Why copy the element? Every lane needs the same vector element (lecture 00,
"many rows at once"). A PE gets 32 bits of vector data. In INT16 mode it has
two lanes of 16 bits, so the 32 bits carry the element twice, one copy lined
up with each lane. In INT8 mode there are four lanes and four copies.

One wart. `mode` is 2 bits, so it has a fourth value, 3, that the `case`
doesn't list. No program uses it, but for that value neither output is given
anything, which breaks section 5's advice. The synthesis log shows the
result: the tool added latches on both outputs, 14 bits on the address and 32
on the data, and printed a warning. For modes 0, 1 and 2 a latch simply
passes its input through, so the chip works. This is staff code, and tidying
it is one small thing Part 3 could do.

**Now the timing, which is why there are two address inputs.** The address
side works in the cycle of the `READ`: it needs this cycle's element number.
MEM1 answers one cycle later, by the read rule. The data side works on that
answer, so it runs one cycle after the `READ`, and it still needs to know
which half was asked for. By then `buf_inst` has moved on to the next
element. The data side needs **last cycle's** element number and **last
cycle's** mode.

That is what `memb_q` and `mode_q` are for. Lecture 02's question is answered.

Your `buffer.sv` uses the decoder twice, lines 55 to 89:

```systemverilog
// One decoder makes this cycle's MEM1 word address; the other picks last cycle's element.
logic [`MEM1_ADDR_WIDTH-1:0] mem1_addr;
logic [`MEM1_BITWIDTH-1:0]   mem1_word;

vector_decoder u_addr_dec (
    .data_from_mem('0),
    .addr_from_controller(buf_inst.memb_offset),
    .addr_from_controller_reg('0),
    .mode(buf_inst.mode),
    .data_to_pe(),
    .addr_to_mem(mem1_addr)
);

vector_decoder u_data_dec (
    .data_from_mem(mem1_word),
    .addr_from_controller('0),
    .addr_from_controller_reg(memb_q),
    .mode(mode_q),
    .data_to_pe(vector_data),
    .addr_to_mem()
);

array #(
    .DW(`MEM1_BITWIDTH),
    .NW(`MEM1_DEPTH),
    .AW(`MEM1_ADDR_WIDTH)
) u_vector_mem (
    .clk(clk),
    .cen('0),
    .wen('1),
    .gwen('1),
    .a(mem1_addr),
    .d(),
    .q(mem1_word)
);
```

- `u_addr_dec` uses only the address side. It gets this cycle's element number
  and this cycle's mode, and its `addr_to_mem` is MEM1's address. Its data
  inputs are tied to 0 and its data output is left unconnected.
- `u_vector_mem` is MEM1: on, never writing, like MEM0.
- `u_data_dec` uses only the data side. It gets the word MEM1 returned,
  `memb_q` and `mode_q`, and its `data_to_pe` is the buffer's output
  `vector_data`. Its address side is unused.

The drawing below uses plain names for the decoder's pins. "element number" is
`addr_from_controller` on the left box and `addr_from_controller_reg` on the
right one; "word" is `data_from_mem`.

> **✏️ Sketch 2 ★: the vector side.** Redraw this one. Draw the dashed line,
> and say out loud what is on each wire in cycle 8 and in cycle 9, using the
> table underneath.

![Left of a dashed line labelled the READ's cycle: buf_inst.memb_offset, 16 bits, and buf_inst.mode, 2 bits, enter the box u_addr_dec, whose output mem1_addr, 14 bits, goes to the address pin of MEM1. The same two signals also go down, as a 16-bit and a 2-bit bus, to the D inputs of two registers, memb_q of 16 bits and mode_q of 2 bits. The dashed line runs through MEM1 and the two registers. Right of the line, labelled one cycle later: MEM1's output mem1_word, 32 bits, memb_q and mode_q enter the box u_data_dec, whose 32-bit output is vector_data. Note: three things cross the line together, the word from MEM1, memb_q and mode_q.](fig/03/vector-path.svg)

Why two copies of the decoder instead of one? The module has a single `mode`
input, and the two sides need the mode of two different cycles. The table
shows a cycle where they differ.

The recorded run, tile 0. The word from MEM1 gets one row per half. A mode of
0 is INT8 (lecture 01).

| cycle | 7 | 8 | 9 | 10 |
|---|---|---|---|---|
| `buf_inst` | READ, *b* = 0 | READ, *b* = 1 | READ, *b* = 2 | NOP |
| `buf_inst.mode` | INT16 | INT16 | INT16 | 0 |
| `mem1_addr` | 0 | 0 | 1 | 0 |
| `mem1_word` left half, bits 31 to 16 | −1 | −1 | −1 | 0 |
| `mem1_word` right half, bits 15 to 0 | 2 | 2 | 2 | 3 |
| `memb_q` | 0 | 0 | 1 | 2 |
| `mode_q` | 0 | INT16 | INT16 | INT16 |
| `vector_data` (both halves the same) | (not used) | 2 | −1 | 3 |
| `matrix_data` (section 1) | word 0 | word 0 | word 1 | word 2 |
| `pe_inst` (lecture 02) | CLR | MAC | MAC | MAC |

Follow element 1. In cycle 8 the instruction asks for *b* = 1, and
`u_addr_dec` turns that into word address 0. In cycle 9 MEM1 shows word 0,
whose left half is −1 and right half is 2. `memb_q` is 1, its lowest bit is
1, so `u_data_dec` picks the left half, bits 31 to 16, which is −1, and
copies it into both halves: `vector_data` is −1 in bits 31 to 16 and −1 in
bits 15 to 0. In that same cycle 9, `matrix_data` is
word 1 and the PEs are doing a MAC. Everything the second MAC needs has
arrived together.

Cycle 10 is the one that needs two decoders. `buf_inst` is already a `NOP`
with mode 0, but the data side is still finishing element 2 and needs INT16.
`mode_q` has it.

Compare the `vector_data` row with lecture 00's hand table: v = 2, then −1,
then 3, for the three MACs.

## 8. Writing MEM2, one cycle late

Lines 91 to 107 are the last of the file:

```systemverilog
// The PEs' OUT results reach output_data the cycle after the WRITE, so write then.
logic write_control_n;
assign write_control_n = ~wr_pending;
array #(
    .DW(`MEM2_BITWIDTH),
    .NW(`MEM2_DEPTH),
    .AW(`MEM2_ADDR_WIDTH),
    .INITIALIZE_MEMORY(1)
) u_output_mem (
    .clk(clk),
    .cen('0),
    .wen('0),
    .gwen(write_control_n),
    .a(wr_addr),
    .d(output_data),
    .q()
);
```

This memory is wired the other way round from MEM0: `d` is connected and `q`
is not, `wen` is all 0s (write every bit), and `gwen` is a real signal. A
fourth parameter, `INITIALIZE_MEMORY(1)`, tells the simulation model to start
with every word 0, which is lecture 00's "MEM2 starts as all zeros".

`write_control_n` is `~wr_pending`. The memory writes when `gwen` is 0, so it
writes when `wr_pending` is 1. And lecture 02 showed that `wr_pending` is 1
in the cycle *after* a valid `WRITE`. Why wait a cycle?

Because of the same lag as before. In the program, `OUT` comes just before
`WRITE`:

| # | instruction |
|---|---|
| 2 | `NOP \| OUT INT16 \| 1 0 0` |
| 3 | `WRITE 0 \| NOP INT16 \| 1 0 0` |

Instruction 2's PE half, the `OUT`, acts one cycle after its buffer half. So
the `OUT` and the `WRITE` are in the same cycle. The `OUT` puts the result
into a register in each PE (lecture 06), and a register shows its new value
in the next cycle. So the results are on `output_data` one cycle after the
`WRITE` is on `buf_inst`. The buffer has to remember "there was a WRITE" and
"this was its address" for one cycle. Those are `wr_pending` and `wr_addr`.

![The write path. buf_inst.mema_offset, 16 bits, enters D of the register wr_addr, whose output goes to the address pin a of u_output_mem. output_data, 512 bits, enters the data pin d. The single wire cen is tied to 0 and the 512-bit wen to all 0s. The flip-flop wr_pending, whose D is lecture 02's valid-WRITE logic, feeds a NOT gate whose output, write_control_n, goes to gwen as a single wire. Nothing is connected to the 512-bit q. Tag 1: wr_addr is last cycle's address a. Tag 2: wr_pending is 1 the cycle after a valid WRITE. Tag 3: gwen is active-low, so the write happens when wr_pending is 1. Tag 4: by then output_data carries what the PEs' OUT produced.](fig/03/write-path.svg)

The recorded run:

| cycle | 10 | 11 | 12 |
|---|---|---|---|
| `buf_inst` | NOP | WRITE 0 | NOP |
| `pe_inst` | MAC | OUT | NOP |
| `output_data`, four lanes | 0, 0, 0, 0 | 0, 0, 0, 0 | −3, 12, 7, 6 |
| `wr_pending` | 0 | 0 | 1 |
| `wr_addr` | 2 | 0 | 0 |
| `gwen` | 1 | 1 | 0 |

At the rising edge that ends cycle 12, the write rule applies: the MEM2 word
at address 0 becomes −3, 12, 7, 6. That is tile 0's answer.

(`wr_addr` is 2 in cycle 10 because it copies the address field every cycle,
and cycle 9's `READ` had address 2. It only matters when `wr_pending` is 1.)

## 9. Now read your code: all of `buffer.sv`

You have now read every line. The file is your Part 2 design,
`part2/unoptimized_verilog/logical/buffer.sv`. (The final Part 3 design in
`part2/optimized_verilog/` changed this file, so its line numbers don't
match; lecture 08 covers it.) Here is the file as a map:

| lines | what it is | where |
|---|---|---|
| 1 | `` `include "defines.sv" `` | lecture 01 |
| 3–16 | the port list | lecture 01 |
| 20–39 | four delay registers, 35 flip-flops | lecture 02 |
| 41–53 | MEM0: address from the instruction, word out to `matrix_data` | sections 3, 4 |
| 55–57 | two internal buses, `mem1_addr` and `mem1_word` | section 7 |
| 59–66 | `u_addr_dec`: element number → MEM1 word address | section 7 |
| 68–75 | `u_data_dec`: MEM1 word → the wanted element, copied | section 7 |
| 77–89 | MEM1 | section 7 |
| 91–93 | `write_control_n`, one NOT gate | section 8 |
| 94–107 | MEM2: written one cycle after a `WRITE` | section 8 |

And the buffer's behaviour, as the rest of the chip sees it:

- **A `READ` on `buf_inst` in cycle *n* puts the matrix word on `matrix_data`
  and the vector element on `vector_data` in cycle *n* + 1.**
- **A `WRITE` on `buf_inst` in cycle *n* stores whatever is on `output_data`
  in cycle *n* + 1.**

What the buffer costs, apart from the memories themselves: 35 flip-flops, a
few MUXes in the two decoders, an EQ, an AND and a NOT. It is the smallest
part of your design. The Part 3 area and power numbers don't count the
memories at all; lecture 07 shows where that is set up.

## Check yourself

1. A memory has `a` = 5 during cycle 20 and `a` = 6 during cycle 21. What is on
   `q` during cycle 21?
2. INT8 mode, element number 6. Which MEM1 word holds it, and which bits of
   that word?
3. Which pins would you look at to tell whether a memory instance can ever be
   written? Answer for `u_vector_mem` and `u_output_mem`.
4. Why does `u_data_dec` get `mode_q` and not `buf_inst.mode`? Name a cycle of
   the recorded run where it matters.
5. Suppose `gwen` of MEM2 were 0 during the `WRITE`'s own cycle (cycle 11)
   instead of the cycle after. What would MEM2 address 0 hold at the end of the
   run?
6. Tile 1's `WRITE 1` is on `buf_inst` in cycle 17. At which edge is MEM2
   written, at which address, and with what?
7. In cycle 7, the wire `vector_data` actually carries 514, 514 (as two 16-bit
   halves). Using `mode_q` = 0 and `memb_q` = 0 from the table, work out why.
   Does it matter?

## Answers

1. The word at address 5. `q` shows what was asked for one cycle earlier.
2. 6 is 110 in binary. Dropping the lowest 2 bits leaves 1: word 1. The
   dropped bits are 10, which is 2: byte 2, bits `[23:16]`.
3. `gwen` and `wen` (and `cen`). `u_vector_mem` has `gwen` tied to 1, so it
   can never write. `u_output_mem` has `wen` tied to all 0s and `gwen` driven
   by `write_control_n`, so it writes a whole word whenever `wr_pending` is 1.
4. The data side works on the word MEM1 returns, which belongs to last cycle's
   request, so it needs last cycle's mode. Cycle 10: `buf_inst.mode` is 0 (the
   `NOP`), but the word arriving is element 2 of an INT16 read.
5. All zeros. In cycle 11 the PEs are only just doing `OUT`; `output_data`
   still carries 0, 0, 0, 0. The results appear in cycle 12.
6. At the rising edge that ends cycle 18. `wr_pending` is 1 and `wr_addr` is 1
   during cycle 18, and `output_data` carries 8, −6, 0, 0.
7. A mode of 0 is INT8. `mode_q` is 0 in cycle 7 because cycle 6's
   instruction was a `NOP`, whose mode field is 0. In INT8 mode with `memb_q` = 0 the decoder takes the lowest
   byte of the word and copies it four times. The word is −1, 2, so its lowest
   byte is `8'h02`, and four copies are `32'h02020202`. Each 16-bit half is
   `16'h0202`, which is 514. It doesn't matter: in cycle 7 the PEs are doing
   `CLR`, which ignores the vector. A wire always carries something; what
   matters is whether anyone is using it that cycle.
