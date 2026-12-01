# The chip course: your EE 271 accelerator, read as a schematic

This is a short course on one design: the SIMD accelerator in
`part2/unoptimized_verilog/logical/`, the RTL that was submitted for Part 2. By
the end you can open any of its files, say what hardware each line is, and say
what the chip is doing in any clock cycle. That is what Part 3 and the oral exam
both need.

It is written in the same form as the arty-httpd lectures, and it starts where
you are: after arty lecture 03.

## What it assumes

- **Circuits:** gates, MUX, bus, EQ (equality comparator), adders, two's
  complement, critical path. (arty lectures 01–03.)
- **RTL:** `module`, `input logic` / `output logic`, `assign`, `~ & | ^`,
  vectors like `logic [7:0]`, slices `x[15:8]`, concatenation `{a, b}`, literals
  like `8'h06` and `16'd115`, `? :`, `==`, `+`, `-`, `<`, module instances with
  named ports. (The same three lectures.)
- **From EE 271 lecture:** that a flip-flop exists and has setup and hold times.
  Lecture 02 here re-states the little it uses.
- **Nothing about the accelerator.** Lecture 00 rebuilds it from a
  matrix-times-vector on paper. If Part 1 is a blur, that's fine.

Everything else is introduced here, once, before it is used. If you hit a word,
a symbol or a piece of syntax that wasn't, that is a bug in the course: tell
Claude which line.

## How to read it

- Each lecture is short: 15 to 40 minutes of reading.
- **✏️ Sketch** and **✍️ Write** boxes are the same exercise as in the arty
  course: redraw the figure, copy the code beside it, connect them with arrows.
  Here they are optional. The lecture reads straight through without them. Do
  the ones marked ★ if you do any.
- Every number in a table or timing diagram comes from a real simulation of
  your RTL running the small example of lecture 00 (2 PEs, 20 cycles).
- **Check yourself** questions are the kind the oral exam asks. Answer them out
  loud before reading the answers.

## Lectures

| # | Lecture | New RTL | Reads this code |
|---|---|---|---|
| 00 | The job | none | none: the accelerator on paper |
| 01 | Names for wires | `` `define ``, `` `include ``, `typedef struct packed`, `wire` | `defines.sv`, every module's port list |
| 02 | Registers | `always_ff`, `<=`, reset, `if` / `else`, `begin` / `end`, `'0`, `!`, `&&` | the registers in `buffer.sv` and `controller.sv` |
| 03 | Memories and choosing | memories, parameters `#(...)`, `always_comb`, `case`, `{4{x}}` | all of `buffer.sv`, the staff's `vector_decoder` |
| 04 | Control | `typedef enum`, state machines, `else if` chains | all of `controller.sv`, the staff's `instruction_memory.sv` |
| 05 | The whole chip, cycle by cycle | `generate`, `+:` slices | all of `top.sv`, the 20-cycle trace |
| 06 | The datapath | signed arithmetic, `$signed`, casts, `for` as copies, `function` | all of `processing_element.sv` |
| 07 | What synthesis made of it | none | every report of the final run (`caddy-runs/final-p16-t1.24`): timing, area, power, the figure of merit by hand, and the synthesis script |
| 08 | Making it better | a row of registers as one wide register, `localparam`, `logic signed`, `generate if` | the Part 3 design as five diffs (`part2/p3_steps/`, final RTL in `part2/optimized_verilog/logical/`), each with its figure of merit and its reason; what was tried and dropped |

Lectures 00–07 are written. Lecture 07 reads the reports of the final Part 3 run; the Part 3 RTL changes
themselves are a separate lecture, 08.

## Building

```
docs/chip-course/build.sh        # every lecture -> build/chip-course/NN-*.html and .pdf, plus course.html
docs/chip-course/build.sh 02     # one lecture
```

Figures are drawn by `figsrc/NN.py` with `tools/figlib.py` (run with a Python
that has schemdraw; `~/arty-httpd/build/course-venv/bin/python` works). The
trace numbers come from `docs/part2-rtl-src/record.sh part2/unoptimized_verilog
<dir> example` and `tools/vcd_cycles.py`.
