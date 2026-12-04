# Lecture 00 · The job

> **Level:** the whole chip, on paper. No RTL.
> **You arrive with:** arithmetic, two's complement
> **You leave with:** matrix × vector as running sums · lane, PE, mode, tile · the three memories MEM0, MEM1, MEM2 · the eight-instruction program · READ, WRITE, CLR, MAC, OUT · the cycle-count formula

## The problem

The chip does one thing: it multiplies a matrix by a vector. Before any hardware,
do the job by hand on an example small enough to hold in your head. Every later
lecture reuses this example, and every number in the course's tables comes from
your real RTL running it.

The matrix **M** has 6 rows and 3 columns. The vector **v** has 3 elements.

| | col 0 | col 1 | col 2 |
|---|---|---|---|
| row 0 | 1 | 2 | −1 |
| row 1 | 3 | 0 | 2 |
| row 2 | −2 | 1 | 4 |
| row 3 | 0 | −3 | 1 |
| row 4 | 2 | 2 | 2 |
| row 5 | −1 | 4 | 0 |

**v** = (2, −1, 3).

The answer **y** has one number per row. Row *i* of the answer is

y[i] = M[i][0]·v[0] + M[i][1]·v[1] + M[i][2]·v[2]

For row 0: 1·2 + 2·(−1) + (−1)·3 = 2 − 2 − 3 = **−3**. Doing all six rows gives
**y** = (−3, 12, 7, 6, 8, −6).

## 1. One row is a running sum

You didn't compute row 0 in one leap. You kept a running sum and added one
product at a time:

| step | what you did | running sum |
|---|---|---|
| start | set the sum to 0 | 0 |
| column 0 | add 1 · 2 | 2 |
| column 1 | add 2 · (−1) | 0 |
| column 2 | add (−1) · 3 | −3 |
| finish | write down the sum | −3 |

The hardware does exactly these steps. The running sum is called the
**accumulator**, written `acc`. One step that multiplies two numbers and adds
the product to the accumulator is a **multiply-accumulate**, or **MAC**.

The hardware for one row is a multiplier (a block whose output is the product
of its two inputs), an adder, and something that remembers the sum between
steps. Lecture 02 builds the thing that remembers. For now it is a box.

![One lane. A block MUL takes m (one matrix element) and v (one vector element), each a 16-bit bus, and outputs m times v, a 32-bit bus. A block ADD adds that product to the old sum. A box labelled acc remembers one number between steps: its output, 32 bits, is the running sum, which also loops back into the adder. Every line has a short slash across it with its width beside it.](fig/00/lane.svg)

**How to read the lines, in every figure of this course.** A short slash
across a line means the line is several wires side by side (a bus); the number
beside it says how many. A line without a slash is one wire. Here every line
carries a number, so every line has a slash. The widths are the ones the
course's example uses: an element is 16 bits, and a product or a running sum
is 32. Sections 2 and 5 say where those two come from.

This strip of hardware, one multiplier, one adder and one accumulator, is a
**lane**. A lane computes one row of the answer, one column per step.

## 2. Many rows at once

Row 0 and row 1 use the same vector element at each step: both need v[0] at
column 0, both need v[1] at column 1. Only the matrix element differs. So give
each row its own lane, and run all the lanes side by side. At each step every
lane gets the same v[j] and its own M[i][j], and every lane does the same
operation. One instruction, many data: that is what **SIMD** (single
instruction, multiple data) means.

The lanes are packaged in groups. A **processing element**, or **PE**, takes
32 bits of matrix data per step and can split those 32 bits three ways. The
split is called the **mode**:

| mode | elements are | lanes per PE |
|---|---|---|
| INT8 | 8-bit signed integers | 4 |
| INT16 | 16-bit signed integers | 2 |
| INT32 | 32-bit signed integers | 1 |

Our example uses **2 PEs in INT16 mode**, so it has 2 × 2 = 4 lanes and
computes 4 rows at once. The set of rows computed together is a **tile**. Six
rows need two tiles:

- **tile 0** is rows 0, 1, 2, 3
- **tile 1** is rows 4, 5 and two lanes of padding (zeros)

(The real chip has 16 PEs. In INT8 mode that is 64 lanes, so 64 rows per tile.)

## 3. Three memories

A **memory** is a table. You give it a row number, called an **address**, and
it gives back what is stored there, called a **word**. Every word in one memory
has the same number of bits, the memory's **width**. The chip has three.

**What "left" and "right" mean in a word.** A word is a binary number, and it
is written the way any number is written: the smallest place on the right. In
the number 1,234 the ones digit is on the right. In a 32-bit word, bit 0 (the
ones place) is on the right and bit 31 is on the left. That is why Verilog
writes a 32-bit bus as `[31:0]`, high number first. So in this course "left"
and "right" never mean reading order. **Left means the high-numbered bits,
right means the low-numbered bits.** For a 32-bit word:

| | left half | right half |
|---|---|---|
| bits | 31 down to 16 | 15 down to 0 |
| also called | the high half | the low half |

Who fills them? The **test**: a program the staff wrote that runs your design
in simulation. It loads the matrix into MEM0 and the vector into MEM1, starts
the chip, waits for it to finish, and then compares MEM2 with the right answer.
Whenever this course says "the test" or "the recorded run", it means that
program running your RTL on this example.

**MEM0 holds the matrix**, arranged so that one word is everything all the
lanes need for one step: one column of one tile. With 4 lanes of 16 bits a word
is 64 bits. **The tile's first row is in the leftmost lane**, the highest bits
(63 down to 48). The table lists lanes in the order the word is written, left
to right.

| address | lane 0 | lane 1 | lane 2 | lane 3 | which is |
|---|---|---|---|---|---|
| 0 | 1 | 3 | −2 | 0 | tile 0, column 0 |
| 1 | 2 | 0 | 1 | −3 | tile 0, column 1 |
| 2 | −1 | 2 | 4 | 1 | tile 0, column 2 |
| 3 | 2 | −1 | 0 | 0 | tile 1, column 0 |
| 4 | 2 | 4 | 0 | 0 | tile 1, column 1 |
| 5 | 2 | 0 | 0 | 0 | tile 1, column 2 |

Read address 0 against the matrix: 1, 3, −2, 0 is column 0 of rows 0 to 3. PE 0
owns lanes 0 and 1. PE 1 owns lanes 2 and 3.

Two things to hold on to about a MEM0 word:

- **A row of the memory holds a column of the matrix.** "Row" means two
  different things here. One address of MEM0 (one row of the table above) is
  one *column* of one tile, one element for each lane. The test lays the
  matrix out this way when it fills MEM0; the chip never rearranges it.
- **The word's size never changes.** A memory is fixed hardware: MEM0's word
  is always `PE_COUNT` × 32 bits (64 here, 512 on the real chip). The mode
  changes how those bits are cut into elements, so it changes how many
  elements one word holds. Each PE's 32 bits hold 4 elements in INT8, 2 in
  INT16 and 1 in INT32. With 2 PEs that's 8, 4 or 2 rows per tile; with 16
  PEs, 64, 32 or 16.

**MEM1 holds the vector.** Its words are always 32 bits, so in INT16 mode one
word holds two elements. **Here the order is the opposite of MEM0: the first
element goes in the lowest bits.** The elements are packed by counting up from
bit 0. Element 0 takes bits 0 to 15, the right half. Element 1 takes bits 16
to 31, the left half. Element 2 starts the next word at its bit 0. Counted in
bits, nothing is backwards: higher element, higher bits. It only looks
backwards on paper, because writing a word out starts at bit 31.

| address | left half, bits 31 to 16 | right half, bits 15 to 0 |
|---|---|---|
| 0 | v[1] = −1 | v[0] = 2 |
| 1 | 0 | v[2] = 3 |

Word 0 written out in hex is `FFFF0002`: `FFFF` is −1 (element 1), `0002` is 2
(element 0). Element 1 comes first on paper, even though element 0 is the
first one in memory.

So the two memories disagree. In MEM0 the first row is on the **left**; in
MEM1 the first element is on the **right**. That is just how the staff's tools
pack them, and the RTL follows both: you will see it in lecture 03 (which half
of a MEM1 word) and lecture 05 (which slice of a MEM0 word goes to PE 0).

The program never asks for a MEM1 word. It asks for an *element* by number
(0, 1 or 2), and the chip works out which word and which half. Lecture 03 is
about that.

**MEM2 holds the answer.** It starts as all zeros. One word is one tile's
results, in the same lane order as MEM0. When the chip is done it holds:

| address | lane 0 | lane 1 | lane 2 | lane 3 |
|---|---|---|---|---|
| 0 | −3 | 12 | 7 | 6 |
| 1 | 8 | −6 | 0 | 0 |

That is **y**, six real results and two zeros from the padding lanes. The test
passes if MEM2 matches the right answer bit for bit. (The right answer comes
from a Python model of the chip, the thing Part 1 was about.)

## 4. The program

The chip is driven by a list of **instructions**. An instruction has three
parts, separated here by bars:

`READ INT16 0 0 | MAC INT16 | 3 1 1`

- The **buffer half** (left) tells the memories what to do. The **buffer** is
  the part of the chip that contains MEM0, MEM1 and MEM2.
  - `READ mode a b`: fetch the MEM0 word at address *a* and vector element
    number *b*, and put both on wires that run to the PEs. The mode is there
    because the buffer must know how big a vector element is to find element
    *b*. `READ INT16 0 0` is "address 0, element 0, 16-bit elements".
  - `WRITE a`: store the PEs' outputs into MEM2 at address *a*.
  - `NOP`: do nothing. ("No operation.")
- The **PE half** (middle) tells every lane what to do. It is an operation
  followed by the mode, as in `MAC INT16`.
  - `CLR`: set the accumulator to 0.
  - `MAC`: multiply the lane's matrix element by the vector element and add the
    product to the accumulator.
  - `OUT`: copy the accumulator into the lane's output, where WRITE can pick it
    up.
  - `NOP`: do nothing.
- The **repeat part** (right) is three numbers: how many times to run the
  instruction, how much to add to address *a* after each time (0 or 1), and how
  much to add to element number *b* after each time (0 or 1). `3 1 1` means:
  run 3 times, stepping *a* and *b* by 1. That is how one instruction walks across three
  columns.

The whole program for the example is eight instructions, four per tile:

| # | instruction | what it does |
|---|---|---|
| 0 | `NOP \| CLR INT16 \| 1 0 0` | every accumulator = 0 |
| 1 | `READ INT16 0 0 \| MAC INT16 \| 3 1 1` | three MACs: MEM0 addresses 0, 1, 2 with v[0], v[1], v[2] |
| 2 | `NOP \| OUT INT16 \| 1 0 0` | accumulators → outputs |
| 3 | `WRITE 0 \| NOP INT16 \| 1 0 0` | outputs → MEM2 address 0 |
| 4 | `NOP \| CLR INT16 \| 1 0 0` | every accumulator = 0 |
| 5 | `READ INT16 3 0 \| MAC INT16 \| 3 1 1` | three MACs: MEM0 addresses 3, 4, 5 with v[0], v[1], v[2] |
| 6 | `NOP \| OUT INT16 \| 1 0 0` | accumulators → outputs |
| 7 | `WRITE 1 \| NOP INT16 \| 1 0 0` | outputs → MEM2 address 1 |

Instructions 0–3 are tile 0. Instructions 4–7 are tile 1: the same four, with
the MEM0 address starting at 3 instead of 0 and the MEM2 address 1 instead of 0.

> **✏️ Sketch 1 ★: tile 0 by hand.** Copy this table with the last four columns
> empty and fill them in from MEM0, MEM1 and the MAC rule. Then check.

| after | *a* | *b* | v[b] | acc, lane 0 | lane 1 | lane 2 | lane 3 |
|---|---|---|---|---|---|---|---|
| CLR | | | | 0 | 0 | 0 | 0 |
| MAC, 1st time | 0 | 0 | 2 | 2 | 6 | −4 | 0 |
| MAC, 2nd time | 1 | 1 | −1 | 0 | 6 | −5 | 3 |
| MAC, 3rd time | 2 | 2 | 3 | −3 | 12 | 7 | 6 |

The last row is MEM2 address 0. These are the values the accumulators in your
RTL hold in the recorded run.

Two more PE operations exist, `PASS` and `RND`. The matrix-multiply programs
never use them, so they wait until lecture 06.

## 5. Why OUT is its own step

A product of two 16-bit numbers needs up to 32 bits. So the chip's designers
made an accumulator **twice as wide** as an element: 16 bits wide in INT8 mode,
32 bits in INT16, 64 bits in INT32. That holds any single product, and a long
sum of ordinary-sized ones. The answer, though, must fit back into an element.

`OUT` does that squeeze. If the accumulator's value fits in an element, OUT
copies it. If it is too big, OUT gives the largest value an element can hold
(32,767 for 16 bits). If it is too negative, OUT gives the most negative value
(−32,768). This is called **clamping**, or saturating. In the example nothing
is near the limits, so OUT copies.

## 6. Counting steps

The chip runs one step per tick of its clock. One tick's worth of time is a
**cycle**. Count the steps for one tile with *C* columns: 1 CLR, *C* MACs,
1 OUT, 1 WRITE. That is *C* + 3 cycles per tile. Starting up and finishing add
a fixed 8 cycles (lecture 05 accounts for each of them). So

**cycles = tiles × (columns + 3) + 8**

For the example: 2 × (3 + 3) + 8 = **20 cycles**. That is what the simulation
of your RTL reports.

The three official tests, on 16 PEs:

| test | matrix | rows per tile | tiles | cycles |
|---|---|---|---|---|
| INT8 | 1024 × 1024 | 16 PEs × 4 lanes = 64 | 16 | 16 × 1027 + 8 = 16,440 |
| INT16 | 512 × 512 | 16 × 2 = 32 | 16 | 16 × 515 + 8 = 8,248 |
| INT32 | 256 × 256 | 16 × 1 = 16 | 16 | 16 × 259 + 8 = 4,152 |

Part 3 grades the design with one number, its **figure of merit**: time × area
× power, with the time raised to a power so that it counts most. Those three
cycle counts, times the length of one cycle, are that time. The formula already shows one way to shrink it: more
PEs means more rows per tile, so fewer tiles.

## Check yourself

1. In INT8 mode with 16 PEs, how many rows does one tile hold? How many bits
   wide is one MEM0 word?
2. The example runs with 4 PEs instead of 2, still INT16. How many tiles? How
   many cycles?
3. Why does every lane get the same vector element at a given step, but a
   different matrix element?
4. Instruction 5 is `READ INT16 3 0 | MAC INT16 | 3 1 1`. List the three
   (address *a*, element *b*) pairs it uses.
5. In INT8 mode an accumulator holds 300 when OUT runs. What does the output
   get? What if it holds −5?
6. Tile 1 has only two real rows. What do lanes 2 and 3 compute, and why is
   that harmless?

## Answers

1. 16 × 4 = 64 rows. A MEM0 word is 16 PEs × 32 bits = 512 bits.
2. 4 PEs × 2 lanes = 8 rows per tile, so all 6 rows fit in 1 tile.
   1 × (3 + 3) + 8 = 14 cycles.
3. Row *i* of the answer is the sum over columns *j* of M[i][j] · v[j]. At step
   *j* every row needs the same v[j]; the matrix element depends on the row, and
   each lane is a different row.
4. (3, 0), (4, 1), (5, 2).
5. An 8-bit signed element holds −128 to 127, so 300 clamps to 127. −5 fits, so
   the output is −5.
6. Their MEM0 entries are zeros, so they compute 0 · v[j] three times and get 0.
   MEM2 address 1 ends as 8, −6, 0, 0, and the test compares against a
   simulator that pads the same way.
