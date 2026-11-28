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

Notes per experiment (what we expected, what happened, why). Paste the paragraph into `docs/part3-report.md` too:

- **#0 baseline:** the Part 2 submission, synthesized at the handout's 2.0 ns. Power is 73.25 mW dynamic + 3.85 mW
  leakage. The run took 1.47 hours on caddy05.
- **#1 clock 1.5 ns:** expected about 31% better if power only rose with frequency (time term 0.75^2.3 = 0.52, power
  × 1.33). Got 13.4%: timing met with 0.0001 ns to spare, area rose only 2.9%, but power rose 63% (121.75 mW dynamic +
  3.98 mW leakage), which is 22% more than frequency alone explains. Why the extra power: not yet checked against the
  power report. The run took 0.56 hours.
