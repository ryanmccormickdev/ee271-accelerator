# Part 3 experiment log

One row per synthesis run we might cite. FoM = (T8 + T16 + T32)^2.3 × Area(µm²) × Power(mW) × 1e-15, with
T = cycles × clock period (ns). Lower is better. **Power = switching power + leakage power, without internal power**
(staff, Ed #351, Nov 28), taken from the "Total" row of the power table in `results.txt`. Full credit is FoM ≤ 100. A row only counts if the equivalence tests pass (VCS, or at least
`make eq` + `make eq-stress`) **and** worst slack ≥ 0 at that period, and area ≤ 1,000,000 µm².

**% improvement** (the report asks for it) is always `(FoM_before − FoM_after) / FoM_before × 100`, against the
previous best (and also against the baseline, in the last column). `make fom RUN=runs/<tag> BASE=runs/<before>`
prints both numbers.

How to add a row: `make synth PERIOD=... PE_COUNT=... RTL=optimized_verilog TAG=<short-name>` on caddy, then
`make fom RUN=runs/<tag> BASE=runs/<previous best>`, and commit `runs/<tag>/` with this file.

| # | Date | Who | Tag (runs/) | Commit | Change | PEs | Period (ns) | Cycles 8/16/32 | Area (µm²) | Switching + leakage (mW) | Worst slack | FoM | % vs prev best | % vs baseline |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | Nov 20 | Ryan | base-p16-t2.0 | | Part 2 design as submitted | 16 | 2.0 | 16440/8248/4152 | 182,295 | 39.73 + 3.84 = 43.56 | 0.0001 | 708 | — | — |
| 1 | Nov 28 | Ryan | p16-t1.5 | | Same RTL, clock period 2.0 → 1.5 ns | 16 | 1.5 | 16440/8248/4152 | 187,533 | 55.27 + 3.98 = 59.25 | 0.0001 | 511 | 27.8 | 27.8 |
| 2 | Nov 28 | Ryan | p16-t1.0 | | Same RTL, clock period 1.0 ns | 16 | 1.0 | 16440/8248/4152 | 182,733 | 102.01 + 3.89 = 105.90 | **−0.3604 (fails)** | not valid | — | — |
| 3 | Nov 28 | Ryan | s1_base-p16-t1.5 | | Same RTL; synthesis script keeps the output memory (`set_dont_touch`) | 16 | 1.5 | 16440/8248/4152 | 187,730 | 55.84 + 3.98 = 59.82 | 0.0000 | 517 | −1.1 | 27.0 |
| 4 | Nov 28 | Ryan | s2_pipeline-p16-t1.5 | | Register memory outputs; operand and product registers (LAT = 2) | 16 | 1.5 | 16442/8250/4154 | 235,404 | 70.37 + 5.30 = 75.67 | **−0.1732 (fails)** | (820) | — | — |
| 5 | Nov 28 | Ryan | s3_rnd-p16-t1.5 | | + one shared rounder for all modes | 16 | 1.5 | 16442/8250/4154 | 230,509 | 69.22 + 4.97 = 74.19 | **−0.0640 (fails)** | (788) | — | — |
| 6 | Nov 28 | Ryan | s4_mult-p16-t1.5 | | + four shared multipliers instead of seven | 16 | 1.5 | 16442/8250/4154 | 170,989 | 39.62 + 3.73 = 43.35 | **−0.2373 (fails)** | (341) | — | — |
| 7 | Nov 28 | Ryan | s4_mult-p16-t1.0 | | same, 1.0 ns | 16 | 1.0 | 16442/8250/4154 | 182,140 | 59.50 + 3.89 = 63.39 | **−0.5418 (fails)** | (209) | — | — |
| 8 | Nov 29 | Ryan | s4_mult-p16-t0.8 | | same, 0.8 ns | 16 | 0.8 | 16442/8250/4154 | 168,093 | 78.15 + 3.67 = 81.82 | **−1.0623 (fails)** | (149) | — | — |
| 9 | Nov 29 | Ryan | s5_local-p16-t1.0-l3 | | s5: PE-local instruction decode, pipeline depth 3, flat whole-chip compile | 16 | 1.0 | 16442/8250/4154 | 170,009 | 59.86 + 3.67 = 63.53 | **−0.6590 (fails)** | (196) | — | — |
| 10 | Nov 29 | Ryan | pe/s5_local-l3-t1.0 | | the s5 PE synthesized by itself (one PE, not a chip) | (1) | 1.0 | — | 12,690 (one PE) | 4.48 + 0.27 = 4.76 (one PE) | **−0.1474 (fails)** | — | — | — |
| 11 | Nov 29 | Ryan | pe/s6_isolate-l3-t1.2 | | s6 PE by itself: operand isolation | (1) | 1.2 | — | 12,629 (one PE) | 0.245 + 0.269 = 0.514 (one PE) | +0.0002 | — | — | — |
| 12 | Nov 29 | Ryan | s6_isolate-p16-t1.25-l3-bu | | s6, **bottom-up** whole chip, depth 3 | 16 | 1.25 | 16442/8250/4154 | 201,131 | 23.43 + 4.24 = 27.66 | +0.0112 | **168** | −67% vs row 3 | first valid result below the baseline |
| 13 | Nov 29 | Ryan | s6_isolate-p64-t1.25-l3-bu | | same, 64 PEs (77 min: top stage still retimed) | 64 | 1.25 | 4118/2070/1046 | 800,030 | 94.71 + 16.86 = 111.58 | +0.0112 | **112** | −78% vs row 3 | valid; area under the 1,000,000 cap |
| 14 | Nov 29 | Ryan | pe/s7_isoacc-l3-t1.2 | | s7 PE by itself: also isolates the accumulator | (1) | 1.2 | — | 11,077 (one PE) | 0.172 + 0.246 (one PE) | **−0.3061 (fails)** | — | — | dropped: the extra gates sit in the rounding loop |
| 15 | Nov 29 | Ryan | pe/s6_isolate-l4-t1.0 | | s6 PE by itself, depth 4 | (1) | 1.0 | — | 12,749 (one PE) | 0.292 + 0.274 (one PE) | **−0.1836 (fails)** | — | — | no faster than depth 3 (see note) |
| 16 | Nov 29 | Ryan | pe/s6_isolate-l3-t1.2-gate | | s6 PE by itself + automatic clock gating | (1) | 1.2 | — | 11,848 (one PE) | 0.240 + 0.257 (one PE) | **−0.0246 (fails)** | — | — | area −6%, power about the same |
| 17 | Nov 29 | Ryan | pe/s5_local-l3-t1.2 | | s5 PE by itself (no isolation): the "before" for isolation | (1) | 1.2 | — | 12,222 (one PE) | 3.641 + 0.260 (one PE) | **−0.0523 (fails)** | — | — | — |
| 18 | Nov 29 | Ryan | pe/s6_isolate-l4-t0.9, -l2-t1.6 | | depth 4 at 0.9 ns; depth 2 at 1.6 ns | (1) | 0.9 / 1.6 | — | 12,751 / 11,678 | — | **−0.2549 / −0.0297 (fail)** | — | — | depth 4 again stops at 1.15 ns |
| 19 | Nov 29 | Ryan | s8_valid-p16-t1.24-l3-bu | | **s8: valid bit added to the isolation**, bottom-up, depth 3 | 16 | 1.24 | 16442/8250/4154 | 200,595 | 1.98 + 4.31 = 6.29 | +0.0099 | **37.5** | −93% vs row 3 | **first result under 100.** 0 violating paths |
| 20 | Nov 29 | Ryan | pe/s8_valid-l3-t1.2 | | s8 PE by itself | (1) | 1.2 | — | 12,737 (one PE) | 0.206 + 0.272 (one PE) | +0.0002 | — | — | — |
| 21 | Nov 29 | Ryan | s8_valid-p64-t1.24-l3-bu | | s8, bottom-up, 64 PEs (34 min: no retiming in the top stage) | 64 | 1.24 | 4118/2070/1046 | 798,373 | 10.19 + 17.17 = 27.36 | +0.0099 | **27.0** | −95% vs row 3 | valid, 0 violating paths; the sizing experiment |
| 22 | Nov 29 | Ryan | s5_local-p16-t1.3-l3-bu | | s5 (no isolation), bottom-up | 16 | 1.3 | 16442/8250/4154 | 194,797 | 44.93 + 4.09 = 49.01 | +0.0045 | **316** | −39% vs row 3 | valid "before isolation" number |
| 23 | Nov 29 | Ryan | s8_valid-p16-t1.26-l3-bu-gate | | s8 + automatic clock gating (-gate_clock), bottom-up | 16 | 1.26 | 16442/8250/4154 | 191,726 | 6.87 + 4.10 = 10.97 | +0.0075 | **65** | worse than row 19 | rejected: switching 1.98 → 6.87 mW |
| 24 | Nov 29 | Ryan | s4_mult-p16-t2.2-l2-bu | | s4 (shared multipliers, depth 2, controller-side decode), bottom-up | 16 | 2.2 | 16442/8250/4154 | 194,162 | 28.83 + 4.07 = 32.90 | +0.0125 | **710** | +37% vs row 3 | valid; needs 2.2 ns once its multiplier path is really timed |
| 25 | Nov 30 | Ryan | final-p16-t1.24 (first attempt) | | **not the final design**: the caddy copy had not been updated, so this ran the older RTL (no valid bit, no isolation) with the flat script | 16 | 1.24 | — | 171,048 | 47.18 + 3.65 | −0.3846 | — | — | discarded. The queue now moves such stale results aside and prints which RTL and script a job uses |
| 26 | Nov 30 | Ryan | final-p16-t1.26 | | final design, bottom-up, **standalone `make synthesize`** | 16 | 1.26 | 16442/8250/4154 | 195,016 | 2.00 + 4.20 = 6.20 | **−0.0183** | (37.3, does not count) | — | timing missed. Stage 1 aimed the PE at 1.23 ns and landed at 1.2783 (−0.0483); at 1.21 it lands at 1.2201 and at 1.20 at 1.1998, so the PE result jumps around with the target. Error flag in results.txt is 0, so the stray 1 in rows 12 to 24 came from the shared session, not from the script |
| 27 | Nov 30 | Ryan | final-p16-t1.24 | | **final design, bottom-up, standalone `make synthesize`: THE SUBMISSION RUN** | 16 | 1.24 | 16442/8250/4154 | 201,734 | 2.41 + 4.30 = 6.71 | **+0.0301** | **40.2** | −92% vs row 3 | valid: error flag 0, no Error lines, 0 violating paths, RTL and script identical to `part2/optimized_verilog`. Not identical to row 19 (same RTL, script and period in a shared session): there the PE stage landed at −0.0101 with 7,588 cells, here at +0.0001 with 7,485 cells, so the tool does not repeat exactly between a shared session and a fresh one |
| 28 | Nov 30 | Ryan | final-p16-t1.25-g0.04 | | final design, PE_GUARD 0.04 (same PE target 1.21 ns as row 27), standalone | 16 | 1.25 | 16442/8250/4154 | 201,736 | 3.02 + 4.31 = 7.33 | +0.0066 | **44.7** | worse than row 27 | valid, not used: same PE stage as row 27 (+0.0001) but the top stage gave more switching and less slack at the looser clock |

Notes per experiment (what we expected, what happened, why). Paste the paragraph into `docs/part3-report.md` too:

- **Power definition changed on Nov 28 (Ed #351).** Earlier versions of this table used total power (internal +
  switching + leakage) and gave FoM 1,254 and 1,085 for rows 0 and 1. Row 0's old figure also took its power from
  the quick `report_power` printed in `compile.log` (77.09 mW total) instead of the high-effort report that the
  staff script copies into `results.txt` (91.42 mW total). Every row now uses `results.txt`.
- **#0 baseline:** the Part 2 submission, synthesized at the handout's 2.0 ns. Internal power (not counted) is
  47.86 mW. The run took 1.47 hours on caddy05.
- **#1 clock 1.5 ns:** expected about 31% better if power only rose with frequency (time term 0.75^2.3 = 0.52, power
  × 1.33). Got 27.8%: timing met with 0.0001 ns to spare, area rose 2.9%, switching power rose 39% (a little more
  than the 33% that frequency alone explains). The run took 0.56 hours.
- **#2 clock 1.0 ns:** timing fails by 0.36 ns, so the Part 2 RTL cannot run faster than about 1.36 ns. Not a
  result we can report; it only tells us where the old design's limit is.
- **#3 keep the output memory:** in runs #0 to #2 the tool deleted the output memory (an empty box in synthesis)
  and the write-address registers that only feed it. With `set_dont_touch` on `u_buffer/u_output_mem` the log no
  longer removes `wr_addr_reg` or `wr_pending_reg`. Area changed by +0.1% and counted power by +1.0%, so the FoM is
  1.1% worse. This is the honest baseline at 1.5 ns: the write path is part of the design. In its power report
  the "clock_network" group holds 44.3 of the 55.8 mW of switching power.
- **Nov 28, five runs lost:** s2, s3 and s4 at 1.5 ns and s4 at 1.0 and 0.8 ns ran while all Design Compiler
  licenses were taken (53 to 56 in use by 20 to 22 people). The tool printed SEC-50, skipped the compile and
  reported area 0. Those folders are not results. `scripts/caddy_queue.sh` now waits and retries.
- **#4 to #8 (steps s2 to s4): every run fails timing**, so none of them counts; the FoM in brackets is what it would
  be. What they show:
  - **The "clock network" explanation is confirmed.** Registering the memory outputs (s2) takes the clock_network
    power group from 101.2 mW to 0.1 mW. In s1 the logic fed straight from the memories (the multipliers and the
    accumulate) was counted as clock network, and its paths were not timed at all: the memories are empty boxes
    in synthesis, so a path that starts at their outputs has no start time. **s1's "timing met at 1.5 ns" never
    checked the multiplier.** From s2 on the multiplier is timed, and it does not fit in one 1.5 ns cycle.
  - s2 is bigger and hungrier than s1 (+25% area, +26% counted power) because the tool now has to make the
    multipliers fast. s3 (shared rounder) saves 2%. s4 (four shared multipliers) saves 26% area and 42% power
    against s3: the biggest single gain so far, worth keeping.
  - **Why they fail:** the worst path at 1.5 ns and 0.8 ns starts at a register in the controller (the copy of the
    instruction called mul_inst), crosses into a PE, decodes PASS and the mode, and runs through the operand
    selection and the whole multiplier. Retiming cannot move a register across a module boundary, so it could
    not pull that register into the PE or split the multiplier further. At 1.0 ns the worst path is inside a PE,
    from the operand registers through the multiplier (1.50 ns).
- **Next step s5 (not yet synthesized):** each PE registers its own decoded copy of the mode and PASS flag
  next to its operand registers, and its own decoded copy of the instruction that acts on the accumulator, so no
  path crosses from the controller into the arithmetic. The PE also gets LAT−1 rows of product registers (LAT is
  set in top.sv) for retiming to spread the multiplier over more cycles. Each extra row costs one cycle per test
  (16442 → 16443 for LAT 3 → 4). Passes all local tests at LAT 2, 3, 4 and 5.
- **Rows 9 and 10 (Nov 29): the flat whole-chip compile is the limit, not the PE.** The same PE reaches about
  1.15 ns when synthesized by itself (row 10, where every input also carries the staff's 3/4-period input
  delay) but only 1.62 ns inside the flat 16-PE compile (row 9). In row 9 the worst paths are all inside PEs,
  from a first-stage register through a whole multiplier: the tool spread the pipeline registers badly when it
  had 16 separate copies to retime at once (its own retiming estimate: 2.14 ns for the chip, 1.39 ns for the PE
  alone). The PE compile takes 5 minutes; 40 of row 10's 49 minutes were the license queue.
  - **Decision: bottom-up synthesis** (allowed if explained in the report: staff, Ed #309, #336).
    `part2/optimized_verilog/synth/dc_synth_bu.tcl` synthesizes the PE once with the staff's constraint rules,
    freezes it, then synthesizes top and writes the staff reports for the whole of top.
  - **Where the counted power is:** in row 10, 3.93 of the 4.48 mW of switching power is on combinational nets
    (the multipliers); the 644 registers' output nets carry 0.55 mW. The clock net and internal power are not
    counted.
- **Steps s6 and s7 (not yet synthesized): operand isolation.** s6: the operand registers load zeros unless the
  instruction is MAC or PASS, and the commit-stage mode and shift registers stay 0 unless used. s7: also hides the
  accumulator from the rounder and the clamp outside RND and OUT. Both pass the PE unit test and the equivalence
  tests (s6 also at 32 and 64 PEs: 7234 cycles in total at 64 PEs). **To be honest about in the report:** the
  staff's power number uses the tool's default switching assumption (every input bit random), under which a MAC
  looks rare, so the reported saving will be much larger than the saving on the real programs, where almost
  every cycle is a MAC.
- **Rows 11 to 15 (Nov 29).** Operand isolation cut one PE's counted switching power from 4.48 mW to 0.245 mW
  (row 11). The bottom-up flow works: rows 12 and 13 are valid whole-chip results, 168 at 16 PEs and 112 at 64.
  - **Why the chip's switching power is 6 times the PE-alone prediction (1.44 mW per PE instead of 0.23):** for
    power the tool runs a random zero-delay simulation in which every input, including rst_n, toggles at random.
    A reset or idle controller sends the PEs all zeros, and all zeros decodes as MAC, so the multipliers stayed
    busy. Step **s8_valid** adds the controller's valid bit (0 when idle or reset) to the isolation condition.
  - **Depth 4 is no faster than depth 3 (row 15):** every PE-alone run ends near 1.15 to 1.2 ns whatever the
    target. The retiming step's own lower bound is 1.4 to 1.5 ns in all of them, which fits a limit set by the
    PE's input paths (3/4 of the period is taken by the input delay, and the instruction decode sits between the
    input and the first register) rather than by the multiplier. Registering the instruction at the PE boundary
    would remove that limit; not done yet.
- **Row 27 (Nov 30) is the number to report: FoM 40.2.** It is the fresh standalone run of the submission folder, which is what graders reproduce. Row 19's 37.5 came from the same design in a shared tool session and did not repeat exactly, so the report's final figure and all percentages should use 40.2 (517 → 40.2 is −92%).
- **Nov 30: the official VCS equivalence tests pass for the final design** (`make vcs-eq RTL=optimized_verilog MODE=all`, repo at 7101414 or later): INT8 16,442, INT16 8,250, INT32 4,154 cycles, the same counts as the local simulators.
- **Row 19 (Nov 29): FoM 37.5, under the full-credit line of 100.** With the valid bit in the isolation
  condition each PE's counted switching power in the chip is 0.10 mW (it was 1.44 mW in row 12). Leakage is now
  two thirds of the counted power. Checked: 0 violating paths in the QoR report, and the RTL in the run folder is
  identical to part2/p3_steps/s8_valid.
  - The "1" on the second line of results.txt for runs made inside a batch session is the tool's error flag
    carried over from earlier in the same session (the first job of every session shows 0; no Error lines in
    these jobs' own logs). The final run for submission must be a fresh `make synthesize`, where it should be 0.
- **Rows 21 to 24 (Nov 29).** Valid numbers for the report's step-by-step table, all bottom-up at 16 PEs unless
  noted: s4 710 (2.2 ns) → s5 316 (1.3 ns) → s6 168 (1.25 ns) → s8 **37.5** (1.24 ns); 64 PEs: s6 112, s8 **27.0**.
  Clock gating made the counted power worse (row 23) and is not used. Cause not investigated yet.
- **Final design chosen: s8_valid, 16 PEs, 1.24 ns** (now in part2/optimized_verilog, with the bottom-up script as
  dc_synth.tcl). 64 PEs scores better (27.0) but is not needed for full credit, takes longer, and does not run
  with the staff's default PE count; it is reported as the sizing experiment.
