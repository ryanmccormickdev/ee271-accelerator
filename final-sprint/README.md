# Final sprint: Parts 3 and 4 submission

**Due tonight, Fri Dec 4, 11:59 PM PT** (Ed #369). No late submissions. Gradescope keeps your **latest** upload, so
upload early and upload again after each edit.

Rebuild after editing: `./build.sh` (everything), `./build.sh p3`, `./build.sh p4`, `./build.sh zip`.

| Gradescope slot | File to upload | Status |
|---|---|---|
| Part 3 code | `1-part3-code/assignment3.zip` | **done**, checked against the 40.2 run |
| Part 3 report | `2-part3-report/part3-report.pdf` (built from `part3-report.tex`, LaTeX) | new draft (Dec 4, 9 PM): one entry per design with its FoM and a diagram; edit the text, then `./build.sh p3` |
| Part 4 code | `3-part4-code/ee271_fall2025_assignment4.zip` | **done**, the staff `make submission` output |
| Part 4 report | `4-part4-report/part4-writeup.pdf` (built from `part4-writeup.html`) | complete; fix 2 sentences + partner |

---

## Task list

1. **Safety net (10 min):** check the names in `part3-report.tex` (Luis is on it now), then run `./build.sh` and upload all four
   files now. Add your partner as a group member on **each** of the four submissions. If Gradescope asks you to
   assign PDF pages to questions, do it.
2. **Part 4 write-up (15 min):** open `4-part4-report/part4-writeup.html` in an editor and look for the `TODO`
   comments. Reword "In Verilog I wrote the control myself" and "every waveform signal is one I wrote", since
   Claude wrote that RTL. Add a one-line AI disclosure and your partner's name if they're on it.
   Then `./build.sh p4`, check the PDF and upload it again.
3. **Part 3 report (the rest of the night):** rewrite it however you like. Keep the checklist below open while you
   write. Do the AI reflection last, from `ai-reflection-notes.md`. Then `./build.sh p3` and upload again.
4. **Last check, before 11:30 PM:** open each uploaded file on Gradescope and confirm it's the newest version and
   your partner is on it.
5. Optional, afterwards: copy the final report back into `docs/` and commit.

---

## Part 3 report: what's required (exact wording)

**Handout §2.3 "Submission"** (`handouts/Project_Part_3.pdf`, revised Nov 15):

> Your submission will consist of a report in which you document the following:
> 1. A short description of each optimization you performed.
> 2. How that optimization changed your FoM. (Percentage Improvement)
> 3. A short reflection about why you think the optimization had the observed change.
> 4. Your final FoM.
> 5. A 1-page reflection on your use of AI tools throughout this project.

**Ed #400** (staff, today 5:52 PM, "How detailed should the report be?"):

> Please include the following:
> - A summary of all designs you tried out and what FoM each one corresponded to.
> - A description of each optimization technique you applied. Include a brief, concise description of how you
>   applied that optimization and how did it affect your FoM.
> - AI usage disclosure.
>
> You free to choose the presentation style however you want as long as you meet the above requirements.

**Ed #399** (staff, today): AI for polishing the report text "is permitted as long as you have verified it. Do not
forget to credit this as necessary."

**Grading and the FoM rules:**
- Handout §2.1: FoM = (T_int8 + T_int16 + T_int32)^2.3 · Area (µm²) · Power (mW) · 10^-15, with T = cycles × period.
  93% of the credit needs FoM < 50 with area < 1,000,000 µm²; the other 7% is relative to the class. Our notes
  record Ed #332 relaxing full credit to FoM ≤ 100. At **40.2 and 201,734 µm²** you're under both.
- Ed #351: power = switching + leakage (no internal power).
- Ed #393: bottom-up synthesis is allowed, and max_capacitance and max_fanout violations are OK. You may not change
  the library, wire-load model, operating conditions, I/O constraints or high-fanout settings, and may not
  synthesize at a tighter clock and relax it afterwards. Our flow follows all of these; the report says so in
  "How we measured" and step 3.

### Checklist for your rewrite

- [ ] Team names (both partners)
- [ ] **Final FoM: 40.2** (16 PEs, 1.24 ns, slack +0.0301 ns, area 201,734 µm², power 2.41 + 4.30 = 6.71 mW,
      cycles 16,442 / 8,250 / 4,154)
- [ ] How FoM was measured (formula, which report lines give area and power, cycles from the equivalence tests)
- [ ] **Every design tried, with its FoM** (Ed #400). The appendix table covers this; keep it or fold it in.
- [ ] For **each** optimization: what it is, **how you applied it**, the FoM before → after with the **% change**,
      and **why** you think it changed. The five steps:
  - [ ] 1. Shorter clock: 708 → 517, 27% better
  - [ ] 2. Pipeline + one shared rounder + four shared multipliers: 517 → 710, 37% worse (honest timing at 2.2 ns)
  - [ ] 3. PE-local decode, 3-stage pipeline, bottom-up synthesis: 710 → 316, 55% better
  - [ ] 4. Operand isolation: 316 → 168, 47% better
  - [ ] 5. Valid bit in the isolation: 168 → 40.2, 76% better (total 94% better than Part 2)
- [ ] Things tried and not kept (clock gating, accumulator isolation, 4-stage pipeline, guard band, 64 PEs)
- [ ] Verification (VCS equivalence screenshot is `img/part3-vcs-eq.png`)
- [ ] **AI reflection, about one page**, which includes the disclosure that Claude drafted the report text (Ed #399)
- [ ] It all comes from the submitted run: the numbers above are in the zip's `synth/results.txt` and `reports/`

Where the numbers come from: `docs/experiments.md` (every run, rows 0 to 28), `caddy-runs/final-p16-t1.24/`
(the submitted run), `caddy-runs/summary.txt` (one line per run). The explainers: `docs/site/p3-explainer/index.html`
and chip-course lecture 08 (`docs/chip-course/08-making-it-better.md`).

**Editing the LaTeX:** the text is in `2-part3-report/part3-report.tex`; each design is a `\design{n}{name}`, a `\fom{...}` line, paragraphs, and a `\fig{...}`. The diagrams are in `fig/designs.tex` (one command per design) on top of `fig/parts.tex`. `./build.sh p3` rebuilds; errors are in `2-part3-report/build/part3-report.log`. The earlier Markdown draft is in `old-markdown-draft/`.

---

## Part 4 write-up: what's required (exact wording)

**Handout "Submission"** (`part4/README.md` and `handouts/Project_Part_4.pdf`, identical):

> 1. Run `make submission` in the top repository directory and submit the generated zip file.
> 2. Submit a write-up with the following:
>    - Screenshot of ProcessingElement unit test passing
>    - Screenshot of MainBuffer unit test passing
>    - Screenshot of Accelerator test passing
>    - Screenshot of RTL simulation passing after `make vcs` command
>    - Screenshot of the RTL simulation waveform
>    - Add a brief note about notable differences between designing in SystemC and Verilog. How is control
>      different? Which is easier to debug? Which might be more performant / has more area?

Part 4 is optional extra credit (+5% of the project component, Ed #243) and wasn't on the oral (#384).

**Is the current write-up enough? Yes.** It has all five screenshots (sections 1 to 5) and a note that answers all
three questions: control, debugging, performance and area (section 6). Nothing more is asked for. The only fixes
are the two inaccurate "I wrote" sentences, an AI disclosure line, and the partner's name.

Checklist:
- [ ] PE unit test screenshot (`part4-screenshots/pe-unit-test.png`)
- [ ] MainBuffer unit test screenshot (`mainbuffer-unit-test.png`)
- [ ] Accelerator test screenshot (`accelerator-test.png`)
- [ ] `make vcs` passing (`rtl-sim-vcs.png`, plus the command in `rtl-sim-vcs-2.png`)
- [ ] Waveform (`waveform.png`; `waveform-2.png` and `waveform-3.png` are spares)
- [ ] Note: control / debugging / performance and area
- [ ] Names, and an AI disclosure line

---

## What the zips contain

### Part 3 code: `1-part3-code/assignment3.zip` (152 KB, 108 entries, top folder `ee271_part3/`)

What staff asked for (Ed #393, #394, #398): all the scripts, source and log files for the run that gives the
reported FoM, so they can reproduce it. They need at least every `.sv` file and `dc_synth.tcl`. Leave out `.git` and
the Nangate library folder: staff have it, and big zips caused Gradescope 500/502 errors today. Our zip has neither.

```
ee271_part3/
├── README.txt                              how to reproduce: make synthesize CLK_PERIOD=1.24, and the script change
├── part2/optimized_verilog/
│   ├── logical/                            THE FINAL RTL
│   │   ├── processing_element.sv  buffer.sv  controller.sv  top.sv     (ours, step s8)
│   │   └── instruction_memory.sv  array.sv                              (staff, unchanged)
│   └── synth/
│       ├── dc_synth.tcl                    the bottom-up script used for the final run
│       ├── dc_synth_flat.tcl               the staff's original flat script, for comparison
│       ├── dc_synth_pe.tcl                 one PE alone (exploration runs)
│       ├── Makefile  defines.sv  macros/array.sv
│       ├── compile.log  results.txt        outputs of the final run (FoM 40.2)
│       └── reports/                        16 reports: area, power, timing, qor, design checks (+ hierarchical / per-PE extras)
├── part2/p3_steps/s1_base … s8_valid/logical/   RTL of every step in the report (8 steps × 6 .sv files)
├── scripts/caddy_queue.sh  caddy_batch.sh  the license-wait queue and the one-session batch runner
└── docs/experiments.md                     log of every run (rows 0 to 28), the source of the appendix table
```

Checked today: the four RTL files, `dc_synth.tcl` and the synth `Makefile` are byte-identical to
`part2/optimized_verilog/` in the repo **and** to the files in the final run's folder (`caddy-runs/final-p16-t1.24/`).
`compile.log` and `results.txt` are byte-identical to that run's. Not included: the VCS equivalence logs (the report
has the screenshot instead).

### Part 4 code: `3-part4-code/ee271_fall2025_assignment4.zip` (141 KB, 4 files)

This is exactly what the staff's `make submission` target zips (see `part4/Makefile`):

```
cmod/Accelerator/Accelerator.h                          our TODO block (top level)
cmod/Accelerator/ProcessingElement/ProcessingElement.h  our TODO block
cmod/Accelerator/MainBuffer/MainBuffer.h                our TODO block
hls/Accelerator/Catapult/Accelerator.v1/concat_Accelerator.v   the RTL Catapult generated (2 MB, 282 modules)
```

The three headers are byte-identical to `part4/` in the repo. The zip was built on FarmShare on Nov 30 after the
tests passed and copied to `~/Downloads`. Nothing to change.

---

## The folder

```
final-sprint/
├── README.md                 this file
├── build.sh                  rebuilds the PDFs and the Part 3 zip
├── ai-reflection-notes.md    facts for the AI reflection: who wrote what, every tool we built, what went wrong
├── 1-part3-code/             assignment3.zip + ee271_part3/ (its unzipped contents; edit there, then ./build.sh zip)
├── 2-part3-report/           part3-report.tex (edit) → .pdf;  fig/ (diagrams: parts.tex, designs.tex; ai/ screenshots);  img/;  old-markdown-draft/
├── 3-part4-code/             ee271_fall2025_assignment4.zip
└── 4-part4-report/           part4-writeup.html (edit) → .pdf;  part4-screenshots/
```

Changes to Claude's Nov 30 draft (today, for Ed #400): an appendix table of every whole-chip run with its FoM,
plus `TODO` comments in both write-ups. The originals are untouched in `docs/`.
