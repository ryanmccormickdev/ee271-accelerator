# Handoff: where things stand (written Mon Nov 30 2026, evening)

Read this first in a new chat. Everything is in this repo (`~/ee271-project`, branch `p3/optimize`, last
commit `cafb580`). The full history of the previous chat is in
`~/.claude/projects/-Users-personal-ryanmccormick/` (`f49770f1-...jsonl` and `272398ea-...jsonl`), but you
should not need it.

## Deadlines

- **Parts 3 and 4: extended to Fri Dec 4, 11:59 PM PT** (Ed #369, Nov 30). Still no late submissions
  (#273). Staff (#376): the extension is "only to relax the license issues"; they expect the project to be
  mostly done by the oral.
- **Oral exam: individual, over Zoom, Dec 3 or 4, in a slot each student books** from the staff email's
  scheduling link (Ed #378, Dec 1; #319). Our notes said Fri Dec 4, 12:15 PM PT: confirm from Ryan's
  booking email. Camera on. Ed #319: 15 minutes, three questions of 10 points (10 / 7.5 / 5 / 2.5),
  RTL and synthesis reports shared on screen, score given at the end; "my partner did that part" is not
  accepted. #343: mostly Part 3, some Part 2, likely no Part 1. #324: no Part 4. Example question (#319):
  point to memory, datapath and control in your design.
- **Newer Ed answers (read Dec 4):** #384 (Dec 2): Part 4 is not on the oral, "since it is an optional
  part". #385 (Dec 3): questions are straightforward and like #319's and the lecture's; lecture concepts
  only "whatever were useful in the project" (nothing on fabrication); grading stays lenient. **#389
  (Dec 3): no handwritten or typed notes.** You may look only at project files (reports, source code, log
  files), nothing else unless the examiner asks. Exam facts, the staff's example questions and the bank
  entry for each are now at the top of `docs/oral-prep/README.md`.
- **Part 3 submission (Ed #393, #394, Dec 4, endorsed student answers):** one zip with all scripts, source
  and log files for the run that gives the reported FoM. Bottom-up synthesis is fine, and
  max_capacitance / max_fanout violations are allowed. Empty SRAM placeholders needn't be mapped, but the
  PEs, buffers and control must be. Don't change the library, wire-load model, operating conditions, I/O
  constraints or the high-fanout settings, and don't synthesize at a tighter clock and relax it afterwards.
- **Dec 1 lecture (transcript in `build/lecture17/`, gitignored):** CAs give the exams; showing up is at
  least 25%. "It could be anything, but it will cover part one to part three" (so Part 1 is possible, against
  Ed #343); no HLS. Named topics: point to the memory / datapath / control instances (`u_buffer` with
  `u_matrix_mem`, `u_vector_mem`, `u_output_mem`; `g_pe[i].u_pe`; `u_controller` + `u_instruction_memory`);
  what MEM0/1/2 and the PEs do; the dataflow is **output stationary** (both inputs stream in, the sum stays
  in the PE's accumulator until OUT and MEM2); MACs per cycle by mode (INT16 twice INT32, INT8 four times);
  the timing report's critical path and slack, setup (max) vs hold (min). AI use is fine if you understand
  what it did; "just talk", elaborated answers get full credit, follow-ups give partial credit.
- Full credit on Part 3 is FoM <= 100 (Ed #332; the handout's "< 50 for 93%" is stale).

## Part 3: done, not yet confirmed submitted

- **Final design:** `part2/optimized_verilog/` (RTL = `part2/p3_steps/s8_valid`), 16 PEs, 1.24 ns,
  **FoM 40.2**, slack +0.0301, area 201,734 um^2, power 2.41 + 4.30 mW. Fresh standalone run:
  `caddy-runs/final-p16-t1.24/` (local rsync copy, gitignored). VCS equivalence tests pass
  (16,442 / 8,250 / 4,154 cycles).
- **Report:** `docs/part3-report.md` -> `docs/part3-report.pdf` (6 pages). Rebuild: pandoc with
  `docs/part3-report-style.html` as header, then headless Chrome (see how it was done: `pandoc
  part3-report.md -f gfm -t html5 -s -H part3-report-style.html -o part3-report.html`, strip the title
  block, Chrome `--print-to-pdf`). **Ryan still has to:** replace `PARTNER NAME`, edit the AI reflection
  into his own words, then submit.
- **Zip:** `assignment3.zip` at the repo root (final RTL, scripts, final run's compile.log/results/reports,
  all step folders, queue scripts, experiments log, README). Assembled from `build/submit-part3/`.
- Every run is logged in `docs/experiments.md` (rows 0 to 28); 37.5 was a shared-session run, 40.2 is the
  number to quote.

## Part 4: done, not yet confirmed submitted

- Write-up: `docs/part4-writeup.html` -> `docs/part4-writeup.pdf`, with the five screenshots in
  `docs/part4-screenshots/` and the SystemC-vs-Verilog note.
- Zip is on FarmShare: `scp ryanmdev@login.farmshare.stanford.edu:ee271-p2/part4/ee271_fall2025_assignment4.zip ~/Downloads/`

## Studying (the priority now)

- **The chip course:** lectures in `docs/chip-course/NN-*.md`, built pages in `build/chip-course/`
  (open `NN-*.html` in Firefox; each page has earlier/later links; `course.html` is all of them).
  Rebuild: `docs/chip-course/build.sh [NN]`. Figures: `docs/chip-course/figsrc/NN.py` with
  `~/arty-httpd/build/course-venv/bin/python`.
- **Ryan is in Lecture 03** (memories and the vector side, around sections 5 to 7). Order from there:
  03 -> 04 -> 05 -> 06 -> 07 (reading the synthesis reports) -> 08 (each Part 3 optimization, two
  sittings). 07 and 08 are new and were checked against the reports and the RTL.
- **Plan for the week:** finish 08 by Tuesday; mock orals Tue to Thu (ask a question, Ryan answers out loud,
  score on the rubric, then target the weak spots); practice pointing at numbers in the report files.
- **How Ryan learns best (from this chat):** a problem first, one idea at a time, tiny worked examples with
  real numbers. Spell everything out: "1 ÷ 2 = 0" confused him; write "element 1 divided by 2, rounded
  down, is word 0". He thinks in buses vs single wires: every multi-bit line in a figure has a slash and
  its width (done in all figures). When he asks "why", answer the why before the how, and fix the lecture
  text where it skipped the motivation (done twice in Lecture 03 today).
- `docs/chip-explorer.html`: interactive gate-level view of the real netlist (built from the 37.5 run).

## Standing rules

- Never run ssh to FarmShare/caddy yourself; Ryan pastes commands and copies results down (rsync/scp).
- Never post, reply or react on Ed. Read only.
- At most 2 Design Compiler sessions per group; don't hold a license idle.
- Commit and push only when Ryan asks. **Uncommitted right now:** lectures 07/08 and all of today's
  chip-course edits (figures, slashes, nav links, Lecture 03 text), `docs/part3-report.*`,
  `docs/part3-report-style.html`, `docs/part4-*`, `docs/img/part3-vcs-eq.png`, the chip explorer. Zips
  are gitignored. `caddy-runs/` IS committed (Dec 3, at Ryan's request, so his partner can read the runs; the
  repo is public and Ryan said that's fine). Before committing a new run, grep it for other users' names.
- No Artifact tool; write local files and give full paths.

## Tools on the cluster (all set up)

- caddy: `cd ~/ee271-p2 && git pull && tcsh`, `source part2/load_modules.sh`, then
  `bash scripts/caddy_queue.sh "final 1.24 16"` (synthesis, waits for a license) or
  `make vcs-eq RTL=optimized_verilog MODE=all` (Python env is `part2/ee271-conda-env`, built with
  `~/miniforge3`).
- FarmShare GUI tools (Verdi): the OnDemand "Caddyshack Desktop" in the browser.
