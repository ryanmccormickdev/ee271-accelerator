# Synthesis run records

`make synth` (on caddy) copies each Design Compiler run here as `runs/<tag>/`: `results.txt`, the area / power /
timing / QoR reports, `compile.log`, and `run.txt` (RTL folder, PE count, clock period, git commit, host, runtime).
The staff flow overwrites its `reports/` on every run. These copies are what the Part 3 report cites, so **commit the
ones you use** (they're small text files) and give them meaningful tags, e.g. `TAG=baseline`, `TAG=p32-t1.8`,
`TAG=mulshare-p48`.

`make fom RUN=runs/<tag> BASE=runs/<other>` computes the FoM and the % change between two records.

## Cycle counts and recomputing the FoM

Cycles come from simulation, not synthesis: a design's count is the same at every clock period. Run from the repo
root on the laptop (`SIM=verilator` takes about a second per test; the default Icarus is slower). Each line prints
`PASS ... cycles=N`. All re-checked Dec 4 2026.

| Runs in this folder | Command | INT8 / INT16 / INT32 cycles |
|---|---|---|
| `base-*`, `p16-*`, `s1_base-*` (Part 2 RTL) | `make eq RTL=unoptimized_verilog SIM=verilator` | 16440 / 8248 / 4152 |
| `s2_pipeline` to `s8_valid`, 16 PEs | `make eq RTL=p3_steps/<step> SIM=verilator` | 16442 / 8250 / 4154 |
| `final-*` (= `s8_valid`) | `make eq RTL=optimized_verilog SIM=verilator` (graded VCS, on caddy: `make vcs-eq RTL=optimized_verilog MODE=all`) | 16442 / 8250 / 4154 |
| `*-p64-*` | add `PE_COUNT=64` to the command above | 4118 / 2070 / 1046 |

FoM for any run: give its folder and its cycles from the table (prints `FoM = 40.24` for the final run):

```sh
python3 scripts/fom.py --run caddy-runs/final-p16-t1.24 --rtl optimized_verilog --cycles 16442 8250 4154
```

Always pass `--cycles`: without it the script falls back to the Part 2 design's cycles, because these folders have
no `run.txt`. By hand, from `final-p16-t1.24/results.txt`: line 1 is the period (1.24 ns), line 6 the power
table's Total row (use **switching** 2.4085e+03 uW and **leakage** 4.3032e+06 nW, not internal power or the
62.2 mW "Total Dynamic Power": Ed #351), line 8 the area. FoM = ((16442 + 8250 + 4154) × 1.24)^2.3 × 201,734 ×
(2.41 + 4.30) × 10^-15 = 40.2.
