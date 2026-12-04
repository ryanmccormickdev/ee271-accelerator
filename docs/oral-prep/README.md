# Oral exam question banks

## The exam (from Ed and the Dec 1 lecture, checked Dec 4 2026)

- **Format:** individual, over Zoom, camera on, at most 15 minutes, Thu Dec 3 or Fri Dec 4, in the slot you booked
  from the staff email (Ed #319, #378). CAs give most of them.
- **Three questions, 10 points each:** 10 = correct or satisfactory; 7.5 = not satisfactory but you walk through
  your thinking; 5 = wrong with a brief explanation; 2.5 = wrong with no elaboration; 0 = you don't show up. Your
  score out of 30 is given at the end. Staff say they will be "as lenient as we can" (#319, #385).
- **Talk out loud.** Elaborated answers get full credit; examiners ask follow-ups when a question is unclear, so
  "I can't answer" is never a zero (Dec 1 lecture). "My partner did that part" is not accepted (#319).
- **What you may look at:** only your project files: reports, source code and log files. No handwritten or typed
  notes, and nothing else unless the examiner asks for it (#389). So this page is for practice before, not
  during. Have open and ready to screen-share: `part2/optimized_verilog/logical/top.sv`, `buffer.sv`,
  `processing_element.sv`, `controller.sv`, and `caddy-runs/final-p16-t1.24/reports/` (`timing_report_maxsm`,
  `area_report_hier`, `power_report`).
- **Scope:** Parts 1 to 3, mostly Part 3 with some Part 2 (#343, lecture). No Part 4 and no HLS (#384:
  "since it is an optional part"). Lecture concepts only "whatever were useful in the project", so nothing on
  fabrication (#385).
- **Example questions the staff named** (#319 and the Dec 1 lecture), and the bank entry that covers each:

  | Staff example | Bank question |
  |---|---|
  | Point to the memory, datapath and control in your design (the module instantiations) | general: "What are the three parts of any accelerator…" |
  | What do MEM0, MEM1, MEM2 and the PEs do? | part1: "What exactly is in one MEM0 entry?", "What does READ do…" |
  | What dataflow does the accelerator implement? (output stationary) | general: "What is the dataflow of this machine…" |
  | How many MACs per cycle in INT8 / INT16 / INT32? (2× and 4× INT32) | part1: "How many multiply-accumulates happen per repetition…" |
  | Show me the critical path in your design; what is its slack? | part3-ppa: "Walk me through your critical path…" |
  | Max (setup) vs min (hold) timing | synthesis: "What is the difference between a setup (max) and a hold (min) check…" |

- **The recap slides** (`DFT and Recap.pdf`, pages 38-39, Canvas file 18046340) list the quarter's question
  topics. The ones that touch the project: setup and hold (and how to fix a violation), dynamic power and what it
  depends on, SRAM, the roofline, how to optimize an AI accelerator, and memory / datapath / control (page 40).

One Markdown file per topic. `docs/oral-prep-src/build.py` turns every `*.md` file in this folder (except
this README and files whose names start with `_`) into the practice page `docs/oral-prep.html`: Drill,
Mock exam, Browse and How to practise.

| Bank | Topic |
|---|---|
| `part1.md` | Part 1: the ISA, the compiler's mapping, PE / buffer / controller semantics, our Python code and how it differs from the staff's |
| `part2-rtl.md` | Part 2: the SystemVerilog RTL and its timing |
| `synthesis.md` | Part 2: synthesis with Design Compiler |
| `part3-ppa.md` | Part 3: power, performance, area and the FoM |
| `general.md` | Across the project: why SIMD, Python vs RTL vs gates, verification, who did what, AI use, Part 4 HLS |

Banks appear in that order; any other bank follows alphabetically.

## Rebuild the page

```sh
python3 docs/oral-prep-src/build.py
```

Standard library only, so any Python 3 works. It prints how many questions each bank contributed and a warning
for every entry it skipped or repaired. Add `--strict` to make it exit with status 1 when there were warnings.
Commit the `.md` files and the rebuilt `docs/oral-prep.html` together.

## The format

```markdown
# <Topic title>

### <Question, phrased the way an examiner would say it>
- **Tags:** part2, timing, controller
- **Level:** core
- **Answer:** <model answer in 2-6 sentences; concrete; may use `code`>
- **Our design:** <optional: what the pair must fill in from their own design, e.g. "Which cycle does your WRITE commit in?">
- **See:** <optional: page and anchor, e.g. docs/part2-rtl.html#timing, or file:line>
```

- **Levels:** `core` (must know cold), `deeper` (a likely follow-up), `stretch` (a hard follow-up).
- **Tags:** lowercase words, comma-separated. Always include the part (`part1`, `part2`, `part3`) or `general`.
  The other tags are topics. The mock exam follows a core question with a deeper one that shares a topic tag,
  so reuse existing tags (Drill's Tag menu lists them with counts) instead of inventing near-duplicates.
  `overview` marks a good opening question.
- Include "why" and "what would happen if" questions, and follow-up chains: a core question followed by its
  deeper follow-up on the same tags.
- **Answer:** one paragraph is the norm. Indented continuation lines are joined, lines starting with `- ` become a
  list, and a fenced code block works, but keep snippets short, and never put a complete module or a
  near-complete datapath in a bank.
- **See:** paths are relative to the repo root (`docs/...`, `part1/...`, `handouts/...`). `file:line` is fine; the
  link opens the file. For `docs/*.html#view/anchor` the build checks that the anchor exists. A link to a page
  that doesn't exist yet shows as plain text until it does.
- `## Section` headings are allowed; Browse shows them.

**Skipped, with a warning:** an entry with no question text, no **Answer**, a **Level** other than the three
above, or the same question twice in one bank. **Repaired, with a warning:** missing **Tags** or no part tag (the
part comes from the file name), a field name written without bold, an unknown field (kept as an extra note).

## Filling in "Our design"

The model answer covers the general case; the examiner will ask about *your* design. Put your answer on the
question's **Our design** line, after the word `Ours:`, then rebuild:

```markdown
- **Our design:** Which PE count did you choose, and what stopped you going higher? Ours: <what you chose>, because <the number that decided it> (<the report or file it comes from>).
```

The page shows the prompt in a yellow box and your answer in green under it, and Browse counts the filled-in
prompts per bank. Update them after each module passes its testbench, after each synthesis run, and after each
Part 3 experiment. Keep only the latest numbers and say which version they come from.

## Adding questions

- **After you finish a module, add the questions you'd ask your partner about it**, especially the ones that made
  you think: why it's done this way, what would break if it were different, how you checked it. Your partner
  practises on them, and you practise on theirs. A pull request's "Explain it" box (the teach-back rule in
  `docs/PLAN.md`) is already an oral answer: turn it into a question, and put the choice itself in `docs/decisions.md`.
- Keep answers checkable: a number you measured, a `file:line`, a cycle. Verify every number by running
  something. For Part 1, `part1/ee271-conda-env/bin/python docs/oral-prep-src/verify_part1.py` re-checks each
  number quoted in `part1.md` against our code and the staff's reference simulator.
- Saved progress is keyed to a question's words (case and punctuation don't matter) and its bank: rewording a
  question or moving it to another bank restarts its spaced repetition, while editing its answer, tags or links
  doesn't.
