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
