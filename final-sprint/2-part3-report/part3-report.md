# EE271 Project Part 3: optimizing the SIMD accelerator

<!-- TODO: put your partner's name here (and add them as a group member on Gradescope). HTML comments like this one don't show in the PDF. -->
**Team:** Ryan McCormick, PARTNER NAME

**Final FoM: 40.2** (16 PEs, 1.24 ns clock, timing met). The Part 2 design scored 708, so the final design is
94% better.

## How we measured

FoM = (T_int8 + T_int16 + T_int32)^2.3 · Area (µm²) · Power (mW) · 10^-15, with T = cycles × clock period in ns.

- **Area** is "Total cell area" from the staff area report.
- **Power** is net switching power plus cell leakage power from the "Total" row of the staff power report, without
  cell internal power (staff ruling, Ed #351).
- **Cycles** are the cycle counts printed by the three equivalence tests.
- **Period** is the period given to synthesis, and a result only counts if the worst slack is not negative.
- The wire-load model, I/O delays and operating conditions are the staff's, unchanged.

## Final design

| PEs | Period | Cycles (int8 / int16 / int32) | Area (µm²) | Switching + leakage (mW) | Worst slack | FoM |
|---|---|---|---|---|---|---|
| 16 | 1.24 ns | 16,442 / 8,250 / 4,154 | 201,734 | 2.41 + 4.30 = 6.71 | +0.0301 ns | **40.2** |

T = (16,442 + 8,250 + 4,154) × 1.24 ns = 35,769 ns, and 35,769^2.3 × 201,734 × 6.71 × 10^-15 = 40.2.

To reproduce: `cd part2/optimized_verilog/synth && make synthesize CLK_PERIOD=1.24`. The run we submit is a fresh run
of exactly that command. Its `results.txt` shows error flag 0 and slack met, and none of the 20 worst paths
violates timing.

## Summary of the steps

Every row is a whole-chip synthesis at 16 PEs that met timing. "Change" compares with the row above.

| Step | Period (ns) | Area (µm²) | Power (mW) | FoM | Change | Total vs Part 2 |
|---|---|---|---|---|---|---|
| Part 2 design as submitted | 2.0 | 182,295 | 43.56 | 708 | | |
| 1. Shorter clock on the same RTL | 1.5 | 187,730 | 59.82 | 517 | 27% better | 27% better |
| 2. Pipeline, one rounder, four shared multipliers | 2.2 | 194,162 | 32.90 | 710 | 37% worse | 0% |
| 3. PE-local decode, 3-stage pipeline, bottom-up synthesis | 1.3 | 194,797 | 49.01 | 316 | 55% better | 55% better |
| 4. Operand isolation | 1.25 | 201,131 | 27.66 | 168 | 47% better | 76% better |
| 5. Valid bit in the isolation (final) | 1.24 | 201,734 | 6.71 | 40.2 | 76% better | 94% better |

Rows 2 to 4 were run in a Design Compiler session shared by several jobs, to save license waits. The final row is
a fresh standalone run.

## The optimizations

### 1. Shorter clock on the Part 2 RTL

- **What we did:** synthesized the unchanged Part 2 design at 1.5 ns instead of 2.0 ns. We also added
  `set_dont_touch` on the output memory, because the tool was deleting it (it is an empty box in synthesis) along
  with the write-address registers that feed it.
- **FoM:** 708 → 517, **27% better**.
- **Why:** time enters the FoM to the power 2.3, so a clock 25% shorter cuts that term by 48%. Switching power
  rose 39% because everything toggles more often, and area rose 3%. At 1.0 ns the design failed timing by 0.36 ns,
  so this RTL could not go much below 1.4 ns.
- **A caveat we found later:** in this design the multipliers were fed straight from the memories. The memories are
  empty boxes in synthesis, so paths that start at their outputs have no start time and were not checked. "Timing
  met at 1.5 ns" never included the multiplier. The power report showed the same thing from another angle: 44 of
  the 56 mW of switching power was filed under "clock network".

### 2. Pipeline registers, one shared rounder, four shared multipliers

- **What we did:**
  - Registered the memory outputs and added operand and product registers in the PE, which adds 2 cycles per test.
  - Replaced the separate rounders for each lane and mode with one shared rounder.
  - Replaced the seven multipliers (four 8-bit, two 16-bit, one 32-bit) with four that are combined according to
    the mode.
- **FoM:** 517 → 710, **37% worse**, at the period where it honestly meets timing (2.2 ns).
- **Why:** this step made the design correct to measure, not faster. Once the memory outputs are registered the
  multiplier path is really timed, and it does not fit in 1.5 ns. The sharing itself worked: compared at the same
  1.5 ns target, the shared-multiplier design was 26% smaller and used 42% less counted power than the version with
  seven multipliers, but both failed timing there. The worst path started at an instruction register in the
  controller, crossed into a PE, decoded the mode, and ran through the whole multiplier. Retiming cannot move a
  register across a module boundary, so the tool could not fix that path.

### 3. PE-local instruction decode, 3-stage pipeline, bottom-up synthesis

- **What we did, RTL:** each PE keeps its own registered, decoded copy of the mode and instruction next to its
  operand registers, so no path runs from the controller into the arithmetic. The PE has a configurable number of
  product register rows (we use a depth of 3) that the tool's retiming spreads through the multiplier. Each extra
  row costs one cycle per test.
- **What we did, synthesis:** we changed the script to a bottom-up flow. Stage 1 synthesizes one PE by itself, using
  the staff's own constraint rules on the PE's ports (same wire-load model, same 3/4-period input delay on every
  input) at a clock 0.03 ns shorter than the target. Stage 2 freezes that PE with `set_dont_touch`, synthesizes
  the top level around the 16 identical copies, and writes the staff reports for the whole of `top`. Every number
  we report comes from those whole-chip staff reports.
- **FoM:** 710 → 316, **55% better**.
- **Why, and the effect of the bottom-up flow on the FoM:** the same PE reached about 1.15 ns when synthesized by
  itself but only about 1.6 ns inside the flat 16-PE compile (the flat run at a 1.0 ns target missed by 0.66 ns).
  In the flat run the worst paths were all inside PEs, through a whole multiplier: with 16 separate copies to
  retime at once the tool placed the pipeline registers badly. Its own retiming estimate was 2.14 ns for the chip
  and 1.39 ns for one PE. We have no valid flat number for this RTL, because the flat compile did not meet timing
  at any period we tried. The cost of freezing the PE is that the tool cannot optimize across the PE boundary; with
  the instruction decoded inside the PE there is little logic left on that boundary.

### 4. Operand isolation

- **What we did:** the PE's operand registers load zeros unless the instruction is MAC or PASS, and the mode and
  shift registers of the final stage stay 0 unless they are used. The multipliers then see constant inputs
  whenever they are not needed.
- **FoM:** 316 → 168, **47% better** (counted power 49.0 → 27.7 mW, area up 3%).
- **Why:** almost all counted power was switching on the nets inside the multipliers: 3.93 of the 4.48 mW of one
  PE's switching power, against 0.55 mW on the outputs of its 644 registers. Holding the multiplier inputs still
  removes that switching. One PE by itself went from 4.48 to 0.245 mW.
- **What this saving does and does not mean:** the staff power report uses the tool's default switching
  assumption, in which every input bit toggles at random. Under that assumption only a fraction of instructions
  are MACs, so the multipliers look idle most of the time and the isolation saves a lot. In the real test programs
  nearly every cycle is a MAC, so the saving on real workloads would be much smaller. We use it because the FoM is
  defined by this report, and we state it plainly here.

### 5. The controller's valid bit in the isolation condition

- **What we did:** the controller already has a valid bit that is 0 during reset and when no instruction is being
  issued. We send it to the PEs and require it in the isolation condition.
- **FoM:** 168 → 40.2, **76% better** (counted switching power 23.4 → 2.4 mW).
- **Why:** after step 4 the chip's switching power was six times what one PE predicted (1.44 mW per PE instead of
  0.23). For power, the tool treats `rst_n` like any other input and toggles it at random. A controller in reset or
  idle sends the PEs all zeros, and all zeros is the encoding of MAC, so the multipliers kept running. With the
  valid bit in the condition, an idle controller no longer looks like a stream of MACs. Leakage is now almost two
  thirds of the counted power. The same caveat as in step 4 applies: this is a saving under the report's switching
  assumption.

## Things we tried and did not keep

| Experiment | Result | Why not |
|---|---|---|
| Automatic clock gating (`compile_ultra -gate_clock`) on the final design | FoM 65 at 1.26 ns, against 37.5 for the same design without it in the same kind of run | counted switching power rose from 1.98 to 6.87 mW; we did not find out why |
| Isolating the accumulator from the rounder and clamp as well | one PE missed timing by 0.31 ns at 1.2 ns | the extra gates sit in the rounding loop, which is already the slow part |
| A 4-stage multiplier pipeline | one PE still stopped near 1.15 ns | the limit is the PE's input paths (3/4 of the period is input delay, then the instruction decode before the first register), not the multiplier |
| A looser clock with a larger guard band (1.25 ns, PE target 1.21 ns) | FoM 44.7, timing met | worse than 1.24 ns on every count |
| 64 PEs instead of 16 | FoM 27.0 at 1.24 ns, area 798,373 µm², timing met | better score, but not needed for full credit, and it does not run with the staff's default PE count; kept as a sizing result |

The 64-PE result came from a shared tool session and was not repeated as a standalone run.

## Repeatability

Design Compiler did not give identical results for identical inputs in different kinds of session. The final
design at 1.24 ns scored 37.5 in a shared session (slack +0.0099 ns) and 40.2 in the fresh standalone run (slack
+0.0301 ns, a PE with 7,485 cells instead of 7,588). We report 40.2 because the standalone run is the one the
submitted files reproduce. The result also moves unpredictably with the target period: at 1.26 ns the same flow
missed timing by 0.018 ns.

## Verification

- For each step: a PE unit test against the staff Python reference, the three official equivalence tests, and nine
  randomized stress runs, in Icarus and Verilator.
- Final design: the three official equivalence tests pass in VCS, in 16,442, 8,250 and 4,154 cycles:

  ![VCS equivalence tests passing for the final design](img/part3-vcs-eq.png)

- The RTL and script in the final run's folder are byte-identical to the submitted `part2/optimized_verilog`.

<div style="break-before: page"></div>

## Reflection on our use of AI tools

<!-- TODO: this is Claude's draft; rewrite it in your own words. Keep it to about one page (handout 2.3 item 5).
Ed #399: AI help on report text is fine if you checked it and say so, and this report's text was drafted by Claude.
Add one sentence saying that. Facts and the list of tools: ../ai-reflection-notes.md -->

**What we used it for.** We used Claude Code (Anthropic) throughout. In Part 1 it built the repository, the test
shortcuts and the explainer pages. In Part 2 the plan was for it to tutor while we wrote the RTL; with the
deadline close and one of us stuck on SystemVerilog, it wrote the buffer, controller, top level and PE instead. In
Part 3 it proposed and wrote every optimization described above, the bottom-up synthesis script and the scripts
that queue jobs on the license server, and it read every report. Ryan ran every synthesis and VCS job on caddy by
hand, decided what to keep, and studied the design through lectures the AI wrote about it.

**What worked.**

- **Verification before licenses.** The AI built a local test flow (unit tests against the staff Python model,
  the official tests, stress tests) before any synthesis. Every RTL step passed it first, so no license time went
  to a broken design.
- **Reading reports for causes.** The three findings that mattered came from reports, not from guesses: the
  multiplier was never timed in the Part 2 design, the flat compile was limiting the PE, and a reset controller
  looked like a stream of MACs to the power tool.
- **Cheap experiments.** Synthesizing one PE alone takes 5 minutes instead of half an hour or more for the chip,
  and running several jobs in one tool session meant one license wait instead of many.

**What did not work.**

- **Its predictions were often wrong.** It predicted the chip's power after isolation from one PE and was off by
  six times. It predicted the final standalone run would repeat 37.5 exactly; it came back 40.2. It never found out
  why clock gating made the counted power worse. The measurements were right; the forecasts were not.
- **Operational mistakes cost hours.** Five early runs came back with area 0 because no license was free. One
  "final" run synthesized old files because its instructions left out a `git pull`. An early attempt by the AI to
  open its own connection to the cluster killed a running synthesis, so Ryan ran every remote command himself.
- **The learning plan failed under time pressure.** The intent was to write the RTL ourselves with the AI as
  tutor. We understand the design from studying it afterwards, which is not the same as having written it.

**What we checked ourselves, and how.** Every number in this report is read from the staff reports of a run on
caddy, not from the AI's estimates. Correctness rests on the staff's equivalence tests. Where a result depends on
an assumption of the tool (the isolation savings), we say so instead of presenting it as a real-world saving.

**What we would do differently.** Start synthesis a week earlier, since licenses were the bottleneck. Write the
first RTL ourselves and have the AI review it. Treat every AI prediction as a hypothesis to measure.

<div style="break-before: page"></div>

## Appendix: every whole-chip synthesis run

<!-- Added Dec 4 for Ed #400 ("a summary of all designs you tried out and what FoM each one corresponded to").
Numbers copied from docs/experiments.md (in the code zip); "#" is that log's row number. -->

All runs at 16 PEs unless noted. A run whose worst slack is negative does not count; its FoM is shown in
parentheses only for comparison. "#" is the row in `docs/experiments.md`, which is in the code zip. Not listed: one discarded run that synthesized stale files (row 25), and the single-PE
exploration runs (rows 10, 11, 14 to 18 and 20), which have no whole-chip FoM.

<div class="appendix">

| # | Design | Period (ns) | Area (µm²) | Switching + leakage (mW) | Worst slack (ns) | FoM |
|---|---|---|---|---|---|---|
| 0 | Part 2 RTL, staff script | 2.0 | 182,295 | 43.56 | +0.0001 | 708 |
| 1 | Part 2 RTL | 1.5 | 187,533 | 59.25 | +0.0001 | 511 |
| 2 | Part 2 RTL | 1.0 | 182,733 | 105.90 | −0.3604 | fails |
| 3 | Part 2 RTL, output memory kept (step 1) | 1.5 | 187,730 | 59.82 | 0.0000 | 517 |
| 4 | + pipeline registers | 1.5 | 235,404 | 75.67 | −0.1732 | fails (820) |
| 5 | + one shared rounder | 1.5 | 230,509 | 74.19 | −0.0640 | fails (788) |
| 6 | + four shared multipliers | 1.5 | 170,989 | 43.35 | −0.2373 | fails (341) |
| 7 | same | 1.0 | 182,140 | 63.39 | −0.5418 | fails (209) |
| 8 | same | 0.8 | 168,093 | 81.82 | −1.0623 | fails (149) |
| 24 | same, bottom-up (step 2) | 2.2 | 194,162 | 32.90 | +0.0125 | 710 |
| 9 | PE-local decode, depth 3, flat compile | 1.0 | 170,009 | 63.53 | −0.6590 | fails (196) |
| 22 | same, bottom-up (step 3) | 1.3 | 194,797 | 49.01 | +0.0045 | 316 |
| 12 | + operand isolation, bottom-up (step 4) | 1.25 | 201,131 | 27.66 | +0.0112 | 168 |
| 13 | same, 64 PEs | 1.25 | 800,030 | 111.58 | +0.0112 | 112 |
| 19 | + valid bit (final RTL), shared session | 1.24 | 200,595 | 6.29 | +0.0099 | 37.5 |
| 21 | same, 64 PEs, shared session | 1.24 | 798,373 | 27.36 | +0.0099 | 27.0 |
| 23 | final RTL + automatic clock gating | 1.26 | 191,726 | 10.97 | +0.0075 | 65 |
| 26 | final RTL, standalone | 1.26 | 195,016 | 6.20 | −0.0183 | fails (37.3) |
| **27** | **final RTL, standalone (submitted)** | **1.24** | **201,734** | **6.71** | **+0.0301** | **40.2** |
| 28 | final RTL, standalone, larger guard band | 1.25 | 201,736 | 7.33 | +0.0066 | 44.7 |

</div>
