# Lecture 01 · Names for wires

> **Level:** wiring only. No new hardware.
> **You arrive with:** bus, slice, concatenation · RTL: `module`, ports, `logic [7:0]`, `x[15:8]`, `{a, b}`, literals, instances · lecture 00's instruction
> **You leave with:** macro, struct, field, type name · RTL: `` `define ``, `` `NAME ``, `` `include ``, `typedef struct packed`, `a.b`, `wire` · the 63-bit instruction layout · the chip's block diagram with every wire named

## The problem

Open `processing_element.sv` and the first thing you meet is this:

```systemverilog
input pe_inst_t     pe_inst,
input logic [`PE_INPUT_BITWIDTH-1:0] vector_input,
```

Neither line says how many wires it is. `pe_inst_t` isn't a width, and
`` `PE_INPUT_BITWIDTH `` isn't a number. Both are names defined in another file,
`defines.sv`. Your four RTL files (`buffer.sv`, `controller.sv`, `top.sv` and
`processing_element.sv`) are short because they lean on that file for
every width and every instruction field. This lecture is that file. It adds no
hardware at all: everything here is a way of naming wires you could already
write with `logic [8:0]` and slices.

## 1. Macros: a name for a piece of text

`defines.sv` is mostly lines like these:

```systemverilog
`define PE_COUNT 16
`define MEM1_BITWIDTH   32
`define PE_INPUT_BITWIDTH        32
`define MODE_INT16 2'd1
```

Each one defines a **macro**: a name that stands for a piece of text.
`` `define PE_COUNT 16 `` says "wherever `` `PE_COUNT `` appears, read `16`".
The character in front is a **backtick** (`` ` ``, the key left of `1`), and it
appears both where the macro is defined and wherever it is used. A name with a
backtick in front is always a macro.

The replacement is done on the text, before anything else looks at the code.
So

```systemverilog
input logic [`PE_INPUT_BITWIDTH-1:0] vector_input,
```

is read as

```systemverilog
input logic [32-1:0] vector_input,
```

which is `logic [31:0]`: a 32-bit bus. Whenever you see `` [`SOMETHING-1:0] ``,
read "a bus `SOMETHING` bits wide".

The first line of each of your files is

```systemverilog
`include "defines.sv"
```

`` `include `` pastes the named file in at that spot, which is how every file
gets the same macros. (If you open `defines.sv`, its first two lines and its
last line, `` `ifndef ``, a `` `define `` and `` `endif ``, only make sure the
file is pasted once. Skip them.)

`defines.sv` is not written by hand. A staff tool, `ivd-gv`, generates it, and
you tell that tool how many PEs you want. With 16 PEs (the default) the macros
you will meet most are:

| macro | text | meaning |
|---|---|---|
| `` `PE_COUNT `` | `16` | number of PEs |
| `` `PE_INPUT_BITWIDTH `` | `32` | bits of matrix data per PE, and of vector data |
| `` `PE_ACCUMULATION_BITWIDTH `` | `64` | bits of accumulator per PE |
| `` `PE_OUTPUT_BITWIDTH `` | `32` | bits of output per PE |
| `` `MEM0_BITWIDTH `` | `512` | width of a MEM0 word: 16 PEs × 32 |
| `` `MEM1_BITWIDTH `` | `32` | width of a MEM1 word |
| `` `MEM2_BITWIDTH `` | `512` | width of a MEM2 word: 16 PEs × 32 |
| `` `MEM0_ADDR_WIDTH ``, `` `MEM2_ADDR_WIDTH `` | `16` | bits in a MEM0 or MEM2 address |
| `` `MEM1_ADDR_WIDTH `` | `14` | bits in a MEM1 address |
| `` `MODE_INT8 ``, `` `MODE_INT16 ``, `` `MODE_INT32 `` | `2'd0`, `2'd1`, `2'd2` | the three modes, as 2-bit numbers |
| `` `BUF_READ ``, `` `BUF_WRITE ``, `` `BUF_NOP `` | `0`, `1`, `2` | the three buffer operations |

Changing the number of PEs for Part 3 means regenerating this file. With 64
PEs, `` `PE_COUNT `` is `64` and `` `MEM0_BITWIDTH `` is `2048`, and your RTL
doesn't change by a character, because it never says 16 or 512.

## 2. Structs: names for the slices of a bus

The PE half of an instruction (lecture 00) is 9 bits: a 2-bit operation code
(**opcode** for short), a 2-bit mode and a 5-bit value. You could carry it as `logic [8:0] pe_inst` and
remember that the mode is `pe_inst[6:5]`. `defines.sv` does this instead:

```systemverilog
typedef struct packed {
    logic [1:0] opcode;
    logic [1:0] mode;
    logic [4:0] value;
} pe_inst_t;
```

(The file writes the widths with macros, `` [`PE_OPCODE_BITWIDTH-1:0] `` and so
on. They are shown here with the numbers filled in.)

A **struct** is a bus whose slices have names. Each named slice is a **field**.
`packed` means the fields sit side by side in one bus with no gaps, **the first
field listed on the left** (the highest-numbered bits), exactly like the
concatenation `{opcode, mode, value}`.

![The bus pe_inst drawn as a bar of three boxes: opcode is bits 8 to 7, mode is bits 6 to 5, value is bits 4 to 0. Note: one 9-bit bus; the struct only names its slices.](fig/01/pe-inst-fields.svg)

`typedef ... pe_inst_t;` gives this shape a **type name**, `pe_inst_t`. (The
`_t` ending is a habit meaning "this is a type", nothing more.) A type name goes
where `logic [8:0]` would go:

```systemverilog
input pe_inst_t pe_inst,     // a 9-bit input bus named pe_inst
```

and a field is picked out with a dot:

```systemverilog
pe_inst.mode                 // the same two wires as pe_inst[6:5]
```

There is no hardware in any of this. `pe_inst.mode` is a slice, and a slice is
free wiring.

## 3. The whole instruction

`defines.sv` builds two more structs the same way. The buffer half:

```systemverilog
typedef struct packed {
    logic [1:0]  opcode;         // READ, WRITE or NOP
    logic [1:0]  mode;
    logic [15:0] mema_offset;    // lecture 00's address a
    logic [15:0] memb_offset;    // lecture 00's element number b
} buf_inst_t;
```

That is 2 + 2 + 16 + 16 = 36 bits. And the full instruction, which contains the
other two structs as fields:

```systemverilog
typedef struct packed {
    buf_inst_t   buf_instruction;   // 36 bits
    pe_inst_t    pe_instruction;    //  9 bits
    logic [15:0] count;
    logic [0:0]  mema_inc;          //  1 bit
    logic [0:0]  memb_inc;          //  1 bit
} instruction_t;
```

36 + 9 + 16 + 1 + 1 = **63 bits**. A field inside a field is reached with two
dots: `inst.buf_instruction.mema_offset` is 16 of `inst`'s 63 wires.

The staff's word for both lecture 00's address *a* and its element number *b*
is **offset**: `mema_offset` is *a*, `memb_offset` is *b*. This course uses the
field names from here on.

> **✏️ Sketch 1 ★: the instruction as a bar.** Draw the bar with its ten
> fields and bit ranges. Under it write the bits of instruction 1.

![The 63-bit bus inst as a bar of ten fields, left to right: opcode bits 62 to 61, mode 60 to 59, mema_offset 58 to 43, memb_offset 42 to 27 (these four are buf_instruction, 36 bits); opcode 26 to 25, mode 24 to 23, value 22 to 18 (these three are pe_instruction, 9 bits); count 17 to 2; mema_inc bit 1; memb_inc bit 0. Under each field are the bits of the instruction READ INT16 0 0, MAC INT16, 3 1 1: 00, 01, zeros, zeros, 00, 01, 00000, 0 to 010, 1, 1.](fig/01/instruction-fields.svg)

The bits under the bar are the real ones the staff's **assembler** (the tool
that turns an instruction written as text into its 63 bits) produced for
`READ INT16 0 0 | MAC INT16 | 3 1 1`. Match them to lecture 00:

- buffer `opcode` 00 is READ. `mode` 01 is INT16. Both offsets are 0.
- PE `opcode` 00 with `value` 00000 is MAC (the table below). `mode` 01 is INT16.
- `count` holds 2, not 3. **The count field stores the number of repetitions
  minus 1**, so it counts down 2, 1, 0 and the repetition where it reads 0 is
  the last. Every instruction that runs once has count 0.
- `mema_inc` and `memb_inc` are both 1: step *a* and *b* by 1 each time.

The PE's operation is spread over two fields. All the everyday operations share
`opcode` 0 and are told apart by `value`:

| operation | `opcode` | `value` | macro for the value |
|---|---|---|---|
| MAC | 0 | 0 | `` `PE_MAC_VALUE `` |
| NOP | 0 | 1 | `` `PE_NOP_VALUE `` |
| OUT | 0 | 2 | `` `PE_OUT_VALUE `` |
| PASS | 0 | 3 | `` `PE_PASS_VALUE `` |
| CLR | 0 | 4 | `` `PE_CLR_VALUE `` |
| RND | 1 | a number 0 to 31 | (lecture 06) |

The macros `` `PE_MAC_OPCODE `` (0) and `` `PE_RND_OPCODE `` (1) name the two
opcodes. (The file also defines `` `PE_NOP_OPCODE ``, `` `PE_OUT_OPCODE `` and
so on. They are all 0.)

Here are all eight instructions of the example as fields:

| # | instruction | buf opcode | mema_offset | memb_offset | PE value | count | incs |
|---|---|---|---|---|---|---|---|
| 0 | `NOP \| CLR` | 2 (NOP) | 0 | 0 | 4 (CLR) | 0 | 0, 0 |
| 1 | `READ 0 0 \| MAC \| 3 1 1` | 0 (READ) | 0 | 0 | 0 (MAC) | 2 | 1, 1 |
| 2 | `NOP \| OUT` | 2 (NOP) | 0 | 0 | 2 (OUT) | 0 | 0, 0 |
| 3 | `WRITE 0 \| NOP` | 1 (WRITE) | 0 | 0 | 1 (NOP) | 0 | 0, 0 |
| 4 | `NOP \| CLR` | 2 (NOP) | 0 | 0 | 4 (CLR) | 0 | 0, 0 |
| 5 | `READ 3 0 \| MAC \| 3 1 1` | 0 (READ) | 3 | 0 | 0 (MAC) | 2 | 1, 1 |
| 6 | `NOP \| OUT` | 2 (NOP) | 0 | 0 | 2 (OUT) | 0 | 0, 0 |
| 7 | `WRITE 1 \| NOP` | 1 (WRITE) | 1 | 0 | 1 (NOP) | 0 | 0, 0 |

`WRITE` reuses the `mema_offset` field for its MEM2 address. The PE `mode` is
1 (INT16) in all eight. The buffer's `mode` is 1 in the two READs and 0 in the
others, where nothing looks at it.

## 4. `wire`

One more spelling, because it is near the top of every file:

```systemverilog
input wire clk,
```

`wire` is an older word for the same thing `logic` declares. In a port list,
`input wire clk` and `input logic clk` make the same one-bit input. The staff
files mix the two. Read `wire` as `logic`.

## 5. Now read your code: the port lists

You can now read the header of every module. Here is the buffer's:

```systemverilog
module buffer (
    input wire clk,
    input wire rst_n,

    input buf_inst_t    buf_inst,
    input logic         buf_inst_valid,

    output logic [`MEM0_BITWIDTH-1:0] matrix_data,
    output logic [`MEM1_BITWIDTH-1:0] vector_data,
    input  logic [`MEM2_BITWIDTH-1:0] output_data
);
```

Line by line: two one-bit inputs (`clk` and `rst_n` are lecture 02's subject);
a 36-bit input `buf_inst`; a one-bit input `buf_inst_valid`; a 512-bit output
`matrix_data`; a 32-bit output `vector_data`; a 512-bit **input** `output_data`.
That last one is named from the chip's point of view: it is the PEs' output,
coming into the buffer to be stored.

Do the same for the other three headers and you get the chip's block diagram.
This is `top.sv` as a drawing: four kinds of box and ten wires between them,
with exactly the names the code uses. (Left out to keep it readable: `clk` and
`rst_n`, which go to every box, and a 7-bit input `instruction_count` that
tells the instruction memory how many instructions the program has.) As in
lecture 00's figure, a line with a slash is a bus and the number beside the
slash is its width; a line without a slash is one wire. Six of the ten are
buses and four are single wires.

> **✏️ Sketch 2 ★: the chip.** Draw the four boxes and the ten wires, with
> their widths. This is the page to keep open for the rest of the course.

![The chip as four boxes; each bus has a slash with its width, and the four one-bit wires have none. instruction_memory outputs inst (63 bits) and inst_valid to the controller, and receives advance_pointer from the controller's inst_exec_begins. The controller outputs pe_inst (9 bits) and pe_inst_valid to the processing elements, and buf_inst (36 bits) and buf_inst_valid to the buffer. The buffer outputs matrix_data (512 bits) to the PEs' matrix_input and vector_data (32 bits) to the PEs' vector_input. The 16 processing elements' vector_output, side by side, returns as the 512-bit output_data into the buffer. Labels: instruction_memory and controller are control, the buffer is memory, the processing elements are datapath.](fig/01/chip.svg)

What each box is, in lecture 00's words:

- **`instruction_memory`** holds the program and hands over one instruction at
  a time on `inst`. (Staff code.) One wire runs backwards, from the controller
  to it, and has a different name at each end: the controller's output
  `inst_exec_begins` is wired to the instruction memory's input
  `advance_pointer`. It means "I am starting this instruction now; show me the
  next one.
- **`controller`** takes each instruction, repeats it `count` + 1 times, and
  sends its two halves where they belong: `buf_inst` to the buffer, `pe_inst`
  to the PEs.
- **`buffer`** contains MEM0, MEM1 and MEM2. On a READ it puts a MEM0 word on
  `matrix_data` and a vector element on `vector_data`. On a WRITE it stores
  `output_data` into MEM2.
- **`processing_element`**, sixteen copies, are the lanes: multipliers, adders,
  accumulators. Each copy gets its own 32 bits of `matrix_data`, all get the
  same `vector_data`, and their outputs sit side by side on `output_data`.

The labels under the boxes are the three-way split EE 271's lectures use for an
accelerator: **control** decides what happens when, **memory** stores the data,
and the **datapath** does the arithmetic. In your design those are the
controller (with the instruction memory), the buffer, and the PEs.

Each of the three `_valid` wires says "the bus beside me means something this
cycle". When `buf_inst_valid` is 0, the buffer ignores `buf_inst`.

## Check yourself

1. How many wires is `buf_inst`? Which bits of it are `buf_inst.memb_offset`?
2. Which bits of the 63-bit `inst` are `inst.pe_instruction.value`?
3. Write `inst.count` as a slice of `inst`.
4. Decode this instruction by hand into lecture 00's notation:
   `000100000000000000110000000000000000000100000000000000000001011`
5. ``output logic [`MEM0_BITWIDTH-1:0] matrix_data`` with 64 PEs: how many wires?
   How many of them go to PE number 0?
6. Point to the memory, the datapath and the control in your design. (This is
   the staff's own example of an oral-exam question.)

## Answers

1. 36 wires. The fields from the left are opcode [35:34], mode [33:32],
   mema_offset [31:16], memb_offset [15:0]. So `buf_inst.memb_offset` is
   `buf_inst[15:0]`.
2. `inst[22:18]`.
3. `inst[17:2]`.
4. Split 2, 2, 16, 16, 2, 2, 5, 16, 1, 1: `00` READ, `01` INT16, mema_offset 3,
   memb_offset 0, PE opcode `00`, mode `01` INT16, value `00000` MAC, count 2,
   incs 1 and 1. So `READ INT16 3 0 | MAC INT16 | 3 1 1`: instruction 5.
5. 64 × 32 = 2048 wires. 32 go to each PE.
6. Memory: `buffer.sv`, which contains MEM0, MEM1 and MEM2 (and the instruction
   memory holds the program). Datapath: `processing_element.sv`, sixteen copies,
   where the multiplying and adding happens. Control: `controller.sv`, which
   turns each instruction into the right `buf_inst` and `pe_inst` every cycle.
