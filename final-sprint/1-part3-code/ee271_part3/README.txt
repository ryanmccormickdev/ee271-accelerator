EE271 Project Part 3 submission
Final design: 16 PEs, 1.24 ns clock, FoM 40.2 (timing met, slack +0.0301 ns).

What is here
  part2/optimized_verilog/logical/     the final RTL
  part2/optimized_verilog/synth/       Makefile, dc_synth.tcl (the bottom-up script used for the final run),
                                       macros/, and the outputs of the final run: compile.log, results.txt,
                                       defines.sv, reports/
      dc_synth_flat.tcl                the staff script as given (one flat compile), for comparison
      dc_synth_pe.tcl                  synthesizes one processing element by itself (used for exploration)
  part2/p3_steps/                      the RTL of each intermediate step named in the report (s1 to s8)
  scripts/                             the helper scripts that queued the synthesis jobs on caddy
  docs/experiments.md                  the log of every synthesis run, with the numbers used in the report

To reproduce the final result
  The synth folder needs the staff library folder as part2/optimized_verilog/synth/lib (unchanged from the
  starter: copy or link part2/unoptimized_verilog/synth/lib). Then, on caddy with the modules loaded:
      cd part2/optimized_verilog/synth
      make synthesize CLK_PERIOD=1.24
  results.txt then holds the period, the error flag, the worst slack, the power table and the cell area.

About the synthesis script
  dc_synth.tcl is the staff script with one change, in the "Synthesize Design" section: it synthesizes the
  processing element once by itself (same wire-load model and input-delay rule as the staff script), freezes
  it, then synthesizes top and writes the staff reports for the whole of top. The wire-load model, I/O delays
  and operating conditions are unchanged. The report explains the approach and its effect on the FoM.
  It also adds extra report files at the end and keeps the output memory with set_dont_touch (Ed #297).

Note on repeatability
  Design Compiler did not give bit-identical results for this design between a shared session and a fresh
  one (FoM 37.5 and 40.2 for the same files and period). The included outputs are from a fresh
  "make synthesize CLK_PERIOD=1.24".
