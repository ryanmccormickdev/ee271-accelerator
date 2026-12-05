# Notes for the AI reflection (Part 3 report, about one page)

These are raw facts to write from. The draft in the report is Claude's, so rewrite it in your own words.
Sources: git history (65 commits, each AI commit has a `Co-Authored-By: Claude` line), `docs/ai-log.md`
(entries Nov 8 to 19), `docs/experiments.md`, `docs/HANDOFF.md`.

## What the rules say

- Handout §2.3 item 5: "A 1-page reflection on your use of AI tools throughout this project."
- Ed #400 (staff, today): the report needs an "AI usage disclosure".
- Ed #399 (staff, today): AI polishing of report text is allowed "as long as you have verified it. Do not forget to
  credit this as necessary."
- Ed #207 (earlier): any AI use is allowed.

**Gap in the current draft:** it never says that Claude drafted the report itself. Add one sentence, for example:
"Claude drafted this report from our experiment log and the synthesis reports; we checked every number against the
reports and rewrote the text."

## Who wrote what (be accurate; the oral exam already tested your understanding)

| Piece | Written by |
|---|---|
| Part 1 Python (PE, main buffer, accelerator) | you (commits "PE done; all tests pass", Nov 13) |
| Part 2 RTL: buffer, controller, top | Claude, at your request, Nov 19 (deadline day) |
| Part 2 RTL: processing element | Claude, Nov 19, at your partner's request |
| Part 3: every optimization step (s1 to s8), bottom-up `dc_synth.tcl`, queue and batch scripts | Claude proposed and wrote them |
| Part 3: running every synthesis and VCS job on caddy, choosing what to keep | you |
| Part 3 report text | Claude drafted it; you're rewriting it |
| Part 4: the three TODO blocks in SystemC | Claude (commit b3f889d); you ran it on FarmShare and took the screenshots |
| Part 4 write-up text | Claude drafted it |

Models: Claude Code with Claude Opus 5.5 (most sessions) and Claude Fable 5.2 (some commits).

## The tools we built together to learn the material (for "what worked")

Learning pages (open with `open docs/<page>`):

1. **Part 1 walkthrough** (`docs/walkthrough.html`): the accelerator animated at the data level, plus "Read the
   code": all 9 starter files in 136 blocks with notes and real recorded values. Its JavaScript model was checked
   against every public test.
2. **Part 1 tutorial** (`docs/tutorial.html`) and **`make tour`** (a mini-debugger stepping a tiny matrix-vector
   multiply) and **`make repl`**.
3. **Part 2 RTL explainer** (`docs/part2-rtl.html`): from the Python model to cycle-accurate SystemVerilog; timing,
   modules, traps.
4. **Part 2 sittings** (`docs/part2-sittings.html`): 16 short sittings for the buffer, controller and top, with a
   **"Watch it run"** cycle-by-cycle simulator of the whole chip and **`make tutor`**, an Ask-Claude chat beside
   each sitting.
5. **Synthesis explainer** (`docs/synthesis.html`): what Design Compiler does and how to read its reports.
6. **Part 3 PPA explainer** (`docs/part3-ppa.html`): the figure of merit, the cycle model, an FoM calculator.
7. **Chip course** (`docs/chip-course/`, lectures 00 to 08): the submitted design file by file, then the
   synthesis reports (07) and each Part 3 optimization (08). Figures generated from code, with every bus width shown.
8. **Chip explorer** (`docs/chip-explorer.html`): a gate-level view of the real synthesized netlist.
9. **Matrix to memory** (`docs/matrix-to-memory.html`): how the matrices are laid out in MEM0/MEM1/MEM2.
10. **Part 3 step-by-step** (`docs/site/p3-explainer/`): "708 to 40.2", including v10: one MAC through the final
    chip, cycle by cycle.
11. **Runs browser** (`docs/site/runs-browser/`, `scripts/runs_*.py`): click through every synthesis run in
    `caddy-runs/`.
12. **Oral-exam practice** (`docs/oral-prep.html`, `docs/oral-prep/`): question banks, drills, a two-person mock
    exam, the staff's example questions. Result: 100% on the oral.

Engineering tools (the verification and license-saving ones the report already mentions):

- Local verification before any license time: `make check` = lint, `pe-unit` (1,753 golden steps from the staff
  Python PE), `ctl-check`, `buf-unit`, `eq` (official tests in Icarus), plus `eq-stress` (9 extra configurations)
  and `eq-both` (Icarus vs Verilator).
- Caddy wrappers (`make vcs-eq`, `make synth`), `scripts/fom.py`, the synthesis queue that waits for a license
  (`caddy_queue.sh`), the one-session batch (`caddy_batch.sh`), and the single-PE quick runs (about 5 min each).

## Things that went wrong (candidates for "what did not work")

- The overnight setup run said the handout PDFs had to be downloaded by hand; they didn't.
- A first "fix" for the staff SRAM model's simulation race broke other designs; two testbench sampling bugs hid real
  failures. Caught by cross-checking two simulators and testing the checks against known-broken designs.
- Predictions were off: chip power after isolation was predicted from one PE and was 6× too low; the standalone
  final run was predicted to repeat 37.5 and gave 40.2; clock gating made counted power worse, and the cause was never found.
- Operational: five early runs came back with area 0 (no license); one "final" run used stale files (no `git pull`);
  an AI attempt to open its own connection to the cluster killed a running synthesis, so you ran every remote
  command yourself after that.
- The learn-by-writing plan (you write the RTL, the AI tutors) gave way under the Nov 19 deadline. You learned the
  design afterwards from the chip course and mock orals instead.

## Your own angle (only you can write these)

- How it felt to learn RTL from an AI-built course instead of writing it first. Did the 100% oral show the
  study route worked, and what would you keep or change?
- One concrete moment where the AI was wrong and you or a test caught it.
- What you'd tell next year's students about using Claude Code on this project.
