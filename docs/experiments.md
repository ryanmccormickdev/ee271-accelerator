# Part 3 experiment log

One row per synthesis run we might cite. FoM = (T8 + T16 + T32)^2.3 × Area(µm²) × Power(mW) × 1e-15, with
T = cycles × clock period (ns). Lower is better. A row only counts if the equivalence tests pass (VCS, or at least
`make eq` + `make eq-stress`) **and** worst slack ≥ 0 at that period, and area ≤ 1,000,000 µm².

**% improvement** (the report asks for it) is always `(FoM_before − FoM_after) / FoM_before × 100`, against the
previous best (and also against the baseline, in the last column). `make fom RUN=runs/<tag> BASE=runs/<before>`
prints both numbers.

How to add a row: `make synth PERIOD=... PE_COUNT=... RTL=optimized_verilog TAG=<short-name>` on caddy, then
`make fom RUN=runs/<tag> BASE=runs/<previous best>`, and commit `runs/<tag>/` with this file.

| # | Date | Who | Tag (runs/) | Commit | Change | PEs | Period (ns) | Cycles 8/16/32 | Area (µm²) | Power (mW) | Worst slack | FoM | % vs prev best | % vs baseline |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | Nov 20 | Ryan | base-p16-t2.0 | | Part 2 design as submitted | 16 | 2.0 | 16440/8248/4152 | 182,295 | 77.09 | 0.00 | 1,254 | — | — |
| 1 | Nov 28 | Ryan | p16-t1.5 | | Same RTL, clock period 2.0 → 1.5 ns | 16 | 1.5 | 16440/8248/4152 | 187,533 | 125.73 | 0.0001 | 1,085 | 13.4 | 13.4 |
| 2 | Nov 28 | Ryan | p16-t1.0 | | Same RTL, clock period 1.0 ns | 16 | 1.0 | 16440/8248/4152 | 182,733 | 214.27 | **−0.3604 (fails)** | not valid | — | — |
| 3 | Nov 28 | Ryan | s1_base-p16-t1.5 | | Same RTL; synthesis script keeps the output memory (`set_dont_touch`) | 16 | 1.5 | 16440/8248/4152 | 187,730 | 124.91 | 0.0000 | 1,079 | 0.5 | 13.9 |

Notes per experiment (what we expected, what happened, why). Paste the paragraph into `docs/part3-report.md` too:

- **#0 baseline:** the Part 2 submission, synthesized at the handout's 2.0 ns. Power is 73.25 mW dynamic + 3.85 mW
  leakage. The run took 1.47 hours on caddy05.
- **#1 clock 1.5 ns:** expected about 31% better if power only rose with frequency (time term 0.75^2.3 = 0.52, power
  × 1.33). Got 13.4%: timing met with 0.0001 ns to spare, area rose only 2.9%, but power rose 63% (121.75 mW dynamic +
  3.98 mW leakage), which is 22% more than frequency alone explains. Why the extra power: not yet checked against the
  power report. The run took 0.56 hours.
- **#2 clock 1.0 ns:** timing fails by 0.36 ns, so the Part 2 RTL cannot run faster than about 1.36 ns. Not a
  result we can report; it only tells us where the old design's limit is.
- **#3 keep the output memory:** in runs #0 to #2 the tool deleted the output memory (an empty box in synthesis)
  and the write-address registers that only feed it. With `set_dont_touch` on `u_buffer/u_output_mem` the log no
  longer removes `wr_addr_reg` or `wr_pending_reg`. Area changed by +0.1% and power by −0.7% (run-to-run noise), so
  this is the honest baseline at 1.5 ns and it costs nothing. In its power report 81% of the power is still in the
  "clock_network" group (101.2 of 124.9 mW).
- **Nov 28, five runs lost:** s2, s3 and s4 at 1.5 ns and s4 at 1.0 and 0.8 ns ran while all Design Compiler
  licenses were taken (53 to 56 in use by 20 to 22 people). The tool printed SEC-50, skipped the compile and
  reported area 0. Those folders are not results. `scripts/caddy_queue.sh` now waits and retries.
