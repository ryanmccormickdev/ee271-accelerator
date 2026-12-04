"""Explainer panels for the run browser (scripts/runs_browser.py).

For every file in caddy-runs/ this builds a right-hand panel that says, for that run and its phase, whether
the file is worth reading and what it means at three levels:

  Concept      what the numbers or lines mean for the chip, in plain words
  Verilog      which module and which lines of the run's RTL they come from (with links)
  Report       which lines of this file to look at (with links that jump to and highlight them)

Most facts are read from the file itself (paths, slacks, cell types, removed registers, power groups), so
they are specific to the run. A few hand-written notes, taken from docs/experiments.md, cover the runs where
something was learned.
"""
import difflib
import html
import os
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "caddy-runs"
STEPS = REPO / "part2" / "p3_steps"
# Lectures, as rendered on GitHub (works for both partners, unlike a local file:// link)
GH = "https://github.com/ryanmccormickdev/ee271-accelerator/blob/p3/optimize/docs/chip-course/"
L07 = GH + "07-what-synthesis-made.md"
L08 = GH + "08-making-it-better.md"

# Which step each step builds on (s7 was dropped, so s8 builds on s6)
PREV_STEP = {"s2_pipeline": "s1_base", "s3_rnd": "s2_pipeline", "s4_mult": "s3_rnd", "s5_local": "s4_mult",
             "s6_isolate": "s5_local", "s7_isoacc": "s6_isolate", "s8_valid": "s6_isolate"}

STEP_INFO = {
    "part2": ("The Part 2 design as submitted (same RTL as s1_base)", "1-step-1-a-shorter-clock-and-what-it-hid"),
    "s1_base": ("s1: the Part 2 RTL; the script keeps the output memory", "1-step-1-a-shorter-clock-and-what-it-hid"),
    "s2_pipeline": ("s2: registers in front of the multiplier and behind it",
                    "2-step-2a-registers-in-front-of-the-multiplier-and-behind-it"),
    "s3_rnd": ("s3: one shared rounder instead of seven", "3-step-2b-one-rounder-instead-of-seven"),
    "s4_mult": ("s4: four shared multipliers do the work of seven", "4-step-2c-four-multipliers-do-the-work-of-seven"),
    "s5_local": ("s5: decode inside the PE, and a deeper pipeline",
                 "5-step-3-decode-inside-the-pe-and-a-deeper-pipeline"),
    "s6_isolate": ("s6: operand isolation (hold the multiplier inputs still when not multiplying)",
                   "6-step-4-operand-isolation"),
    "s7_isoacc": ("s7: also isolate the accumulator (tried, dropped)", "9-tried-and-not-kept"),
    "s8_valid": ("s8: the valid bit joins the isolation condition", "7-step-5-the-valid-bit"),
}

MODULE_ROLE = {
    "top.sv": "Wires the blocks together: the instruction memory, the controller, the buffer and the PEs. The "
              "PEs come from the <code>generate</code> loop named <code>g_pe</code>, so in every report "
              "<code>g_pe[3].u_pe</code> means PE number 3 of that loop.",
    "controller.sv": "Steps through the program: fetches each instruction, counts its repeats, sends the "
                     "buffer half to the buffer and the PE half to every PE. In reports its cells start with "
                     "<code>u_controller/</code> (when the tool keeps it as its own block).",
    "buffer.sv": "Holds the three data memories (matrix, vector, output), turns the controller's offsets into "
                 "memory addresses, hands the PEs their data and writes results to the output memory. In "
                 "reports: <code>u_buffer/</code>.",
    "processing_element.sv": "One PE: multiplies matrix numbers by vector numbers and adds them into its "
                             "accumulator <code>acc</code>, rounds (RND) and clamps the result (OUT). There are "
                             "PE_COUNT copies, so this file is almost all of the chip's area and power.",
    "instruction_memory.sv": "Wraps the memory that holds the program. The memory itself is an empty box in "
                             "synthesis.",
    "array.sv": "The memory model used in simulation. In synthesis the staff flow uses an empty version "
                "(ports, no insides), so the memories have 0 area and paths that start at a memory's output "
                "are not timed.",
    "defines.sv": "The <code>`define</code> constants (PE_COUNT, bus widths, opcodes, modes) and the small "
                  "<code>vector_decoder</code> module the buffer uses to pick an 8, 16 or 32-bit slice of a "
                  "memory word.",
}

# Instance name in a report → (RTL file, what it is)
INSTANCES = {
    "u_controller": ("controller.sv", "the controller"),
    "u_buffer": ("buffer.sv", "the buffer"),
    "u_pe": ("processing_element.sv", "a PE"),
    "u_instruction_memory": ("instruction_memory.sv", "the instruction memory wrapper"),
    "u_matrix_mem": (None, "the matrix memory (an empty box)"),
    "u_vector_mem": (None, "the vector memory (an empty box)"),
    "u_output_mem": (None, "the output memory (an empty box)"),
    "u_addr_dec": ("defines.sv", "a vector_decoder inside the buffer"),
    "u_data_dec": ("defines.sv", "a vector_decoder inside the buffer"),
}

WARN_MEANING = {
    "ELAB-974": "an <code>always_comb</code> block does not set every output in every case, so the tool built a "
                "latch (a register that holds its old value). Usually a missing <code>default</code> or else.",
    "OPT-1207": "a register nobody reads (directly or through logic) is deleted.",
    "OPT-1206": "a register bit that can never change is replaced by a constant.",
    "RTDC-5": "a register has no clock: these are the latches built because of ELAB-974.",
    "RTDC-138": "retiming may not move this register because its output feeds back into its own input "
                "(an accumulator does that by design).",
    "RTDC-103": "a memory (empty box) sits where the tool traces the clock. Harmless here.",
    "UID-401": "the script puts a driving-cell rule on an input port. Harmless, appears in every run.",
    "VER-318": "a signed value is used where an unsigned one is expected. Check the line if results look wrong; "
               "here the equivalence tests pass.",
    "VER-533": "an <code>enum</code> without a width is 32 bits wide; the unused bits become constants "
               "(see OPT-1206).",
    "UIO-231": "caddy was busy, so the tool used fewer CPU cores. Only affects run time.",
    "TIM-134": "a net drives over 1000 inputs (clock or reset). Normal.",
    "OPT-1342": "a script option is ignored by this tool version. Harmless.",
    "LINT-25": "<code>top</code> has no output ports (results only go into the output memory).",
    "LINT-55": "a memory is an empty box (no cells).",
    "LINT-1": "a cell drives nothing.",
    "SEC-50": "<b>no Design Compiler license was free, so nothing was compiled.</b> The run is not a result.",
    "PWR-414": "power: the tool guessed how often the inputs change (no simulation file). Expected.",
    "PWR-415": "power: same guess for register outputs. Expected.",
    "PWR-428": "power: same guess for memory outputs. Expected.",
    "HDL-193": "a cell in the RTL has no effect and is skipped. Usually harmless.",
}

CELL_FAMILY = [
    (r"^(DFF|SDFF)", "register (flip-flop)"),
    (r"^(FA|HA)$", "adder bit (full or half adder): the building block of adders and multipliers"),
    (r"^(AOI|OAI)\d", "carry or general logic (AND-OR-invert); long alternating AOI/OAI chains are an "
                      "adder's carry"),
    (r"^MUX", "a choice between two inputs: an <code>if</code>, <code>case</code> or <code>?:</code>"),
    (r"^X(N)?OR", "XOR: sum bits of an adder, or a comparison"),
    (r"^(BUF|CLKBUF)", "buffer: repeats a signal so it can drive many wires"),
    (r"^INV", "inverter"),
    (r"^(N?AND|N?OR)\d", "plain logic gate"),
]


def esc(s):
    return html.escape(str(s), quote=True)


def md(s):
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


class Ctx:
    """What the explainer knows about one run."""

    def __init__(self, run, row, phase, notes, out_file_page, out_dir_page):
        self.run = run
        self.row = row
        self.phase = phase
        self.notes = notes
        self.is_pe = run.startswith("pe/")
        name = Path(run).name
        m = re.match(r"(s\d_[a-z]+)", name)
        self.step = m.group(1) if m else ("s8_valid" if name.startswith("final") else "part2")
        self.out_file_page = out_file_page
        self.out_dir_page = out_dir_page
        if (RUNS / run / "logical").is_dir():
            self.rtl = Path(run) / "logical"
            self.rtl_note = ""
        else:
            self.rtl = Path("s1_base-p16-t1.5") / "logical"
            self.rtl_note = ("This run's folder has no copy of the RTL. It used the Part 2 files, which are "
                             "identical to s1_base's copy, so the links go there.")
        self.defines = (Path(run) / "defines.sv" if (RUNS / run / "defines.sv").exists()
                        else Path("s1_base-p16-t1.5") / "defines.sv")

    def rtl_file(self, name):
        rel = self.defines if name == "defines.sv" else self.rtl / name
        return rel if (RUNS / rel).exists() else None

    def link_rtl(self, here, name, line=None, text=None):
        rel = self.rtl_file(name)
        text = text or (f"{name}" + (f" line {line}" if line else ""))
        if not rel:
            return f"<code>{esc(text)}</code>"
        tgt = self.out_file_page(rel)
        href = os.path.relpath(tgt, here.parent) + (f"#L{line}" if line else "")
        return f"<a href='{esc(href)}'><code>{esc(text)}</code></a>"


def jump(line, text=None):
    return f"<a href='#L{line}'>{esc(text or f'line {line}')}</a>"


def find_line(lines, pattern, start=0):
    rx = re.compile(pattern)
    for i in range(start, len(lines)):
        if rx.search(lines[i]):
            return i + 1
    return None


def code_lines(path, pattern, limit=6):
    """(line number, text) of lines in an RTL file matching pattern, ignoring // comments."""
    out = []
    try:
        text = (RUNS / path).read_text(errors="replace").splitlines()
    except OSError:
        return out
    rx = re.compile(pattern)
    for i, l in enumerate(text, 1):
        code = l.split("//")[0]
        if pattern == MUL:
            code = strip_index(code)
        if rx.search(code):
            out.append((i, l.strip()))
            if len(out) >= limit:
                break
    return out


MUL = r"([A-Za-z_]\w*|\))\s*\*\s*(\$signed|[A-Za-z_(])"


def strip_index(code):
    """Remove [..] index expressions, so bit-slice math like [16*k +: 16] isn't taken for a multiply."""
    prev = None
    while prev != code:
        prev, code = code, re.sub(r"\[[^\[\]]*\]", "", code)
    return code


def show_code(ctx, here, name, hits):
    if not hits:
        return ""
    s = "<ul class=hits>"
    for n, t in hits:
        s += f"<li>{ctx.link_rtl(here, name, n, f'{name}:{n}')} <code class=snip>{esc(t[:110])}</code></li>"
    return s + "</ul>"


# ---------------------------------------------------------------------------------------------------------
# Parsers


def parse_results(text):
    lines = text.splitlines()
    r = {"period": fnum(lines[0].strip()) if lines else None,
         "err": lines[1].strip() if len(lines) > 1 else None}
    m = re.search(r"slack \((\w+)\)\s+(-?[\d.]+)", text)
    if m:
        r["slack_state"], r["slack"] = m.group(1), float(m.group(2))
    m = re.search(r"^Total\s+([\d.e+-]+) uW\s+([\d.e+-]+) uW\s+([\d.e+-]+) nW", text, re.M)
    if m:
        r["internal"] = float(m.group(1)) / 1000
        r["switching"] = float(m.group(2)) / 1000
        r["leakage"] = float(m.group(3)) / 1e6
    m = re.search(r"Total Dynamic Power\s+=\s+([\d.]+) mW", text)
    if m:
        r["dynamic"] = float(m.group(1))
    m = re.search(r"Total cell area:\s+([\d.]+)", text)
    if m:
        r["area"] = float(m.group(1))
    return r


def parse_timing(text):
    """The first path of a timing report: start, end, points, numbers."""
    lines = text.splitlines()
    t = {"points": [], "ports": []}
    for key in ("Startpoint", "Endpoint"):
        n = find_line(lines, rf"^\s*{key}:")
        if n:
            t[key.lower()] = lines[n - 1].split(":", 1)[1].strip()
            t[key.lower() + "_line"] = n
    p0 = find_line(lines, r"^\s*Point\s+Incr")
    if not p0:
        return t
    i = p0
    while i < len(lines):
        l = lines[i]
        if "data arrival time" in l:
            t["arrival_line"] = i + 1
            break
        if "input external delay" in l:
            t["input_delay"] = fnum(l.split()[3]) if len(l.split()) > 3 else None
            t["input_delay_line"] = i + 1
        m = re.match(r"^\s+(\S+)\s+\(([^)]+)\)", l)
        if m and not l.strip().startswith("clock"):
            name, cell = m.group(1), m.group(2)
            if re.search(r"_X\d+$", cell):
                t["points"].append((i + 1, name, cell))
            else:
                t["ports"].append((i + 1, name, cell))
        i += 1
    for key, pat in (("arrival", r"data arrival time\s+(-?[\d.]+)"), ("setup", r"library setup time\s+(-?[\d.]+)"),
                     ("required", r"data required time\s+(-?[\d.]+)")):
        m = re.search(pat, text)
        if m:
            t[key] = float(m.group(1))
    m = re.search(r"clock \S+ \(rise edge\)\s+([\d.]+)\s+([\d.]+)\s*$", text.split("data arrival time", 1)[-1], re.M)
    if m:
        t["period"] = float(m.group(1))
    n = find_line(lines, r"^\s*slack \(")
    if n:
        t["slack_line"] = n
        t["slack"] = float(lines[n - 1].split()[-1])
        t["slack_state"] = re.search(r"\((\w+)\)", lines[n - 1]).group(1)
    return t


def where_is(name, ctx):
    """Turn a hierarchical cell name into (RTL file, plain description, pieces explained)."""
    parts = name.split("/")
    pieces, file, desc = [], None, None
    if ctx.is_pe:
        file, desc = "processing_element.sv", "the PE (this run synthesized one PE by itself, so names have no prefix)"
    for p in parts[:-1]:
        m = re.match(r"g_pe\[(\d+)\]\.(u_\w+)", p)
        if m:
            file, desc = "processing_element.sv", f"PE number {m.group(1)}"
            pieces.append(f"<code>{esc(p)}</code>: copy {m.group(1)} of the <code>g_pe</code> generate loop in "
                          f"top.sv, instance <code>{m.group(2)}</code>, so processing_element.sv")
            continue
        if p in INSTANCES:
            f, d = INSTANCES[p]
            if f:
                file, desc = f, d
            pieces.append(f"<code>{esc(p)}</code>: {esc(d)}" + (f", so {f}" if f else ""))
            continue
        if p.startswith("mult_x_"):
            pieces.append(f"<code>{esc(p)}</code>: a multiplier the tool built for a <code>*</code> in the RTL")
            continue
        if p.startswith("DP_OP_"):
            pieces.append(f"<code>{esc(p)}</code>: a datapath block, several arithmetic operators "
                          f"(<code>*</code>, <code>+</code>) the tool merged into one piece")
            continue
        if p.startswith("add_x_") or p.startswith("sub_x_"):
            pieces.append(f"<code>{esc(p)}</code>: an adder or subtractor the tool built for a <code>+</code>/"
                          f"<code>-</code>")
            continue
        pieces.append(f"<code>{esc(p)}</code>: a sub-block the tool made")
    leaf = parts[-1]
    if re.match(r"(R_\d+_)?clk_r_REG\d+", leaf):
        pieces.append(f"<code>{esc(leaf)}</code>: a register the <b>retiming</b> step moved or created, so it has "
                      f"no name in the RTL. Go by the prefix and the gates around it")
    elif re.match(r"\w+_reg", leaf):
        sig = leaf.split("_reg")[0]
        fields = re.findall(r"\[([A-Za-z_]\w*)\]", leaf)
        rtl = sig + "".join("." + f for f in fields)
        pieces.append(f"<code>{esc(leaf)}</code>: the register for RTL signal <code>{esc(rtl)}</code> "
                      f"(the tool adds <code>_reg</code> and writes struct fields and bit numbers in brackets)")
    if not file and not ctx.is_pe and not any(p.startswith("g_pe") for p in parts):
        desc = ("the top level, outside the PEs. Only the PEs stay separate blocks; the controller and buffer are "
                "dissolved into top, and a register that retiming creates there gets no u_controller/u_buffer "
                "prefix. So it came from the controller or the buffer: the port the path crosses next tells you "
                "which signal it is")
    return file, desc, pieces


def families(points):
    counts = {}
    for _, _, cell in points:
        base = cell.split("_X")[0]
        for rx, label in CELL_FAMILY:
            if re.match(rx, base):
                counts[label] = counts.get(label, 0) + 1
                break
    return counts


# ---------------------------------------------------------------------------------------------------------
# Hand-written notes for the runs where something was learned (from docs/experiments.md)

PART2_UNTIMED = (
    "<b>What this report cannot show.</b> In this RTL the PE's <code>matrix_input</code> and "
    "<code>vector_input</code> come straight from the memories (empty boxes) into the multiply and the add into "
    "<code>acc</code>. A path that starts at an empty box's output has no start time, so the tool never times it. "
    "The longest real path in the chip, memory → multiplier → adder → <code>acc</code>, is missing from this "
    "report. The path shown is only the slowest of the paths it <i>could</i> time.")

PART2_CLOCKNET = (
    "<b>The large \"clock_network\" share is misleading.</b> The logic fed straight from the memory outputs (the "
    "multipliers and the accumulate) gets filed under clock_network because the tool cannot tell what those wires "
    "are. Step s2 registers the memory outputs and the group drops to about 0.1 mW (log, rows 4 to 8).")

HAND = {
    ("base-p16-t2.0", "compile.log"):
        "<b>The thing to find in this log:</b> search for <code>will be removed</code>. The tool deletes "
        "<code>u_buffer/wr_addr_reg</code> (16 bits) and <code>wr_pending_reg</code>. Concept: <code>top</code> has "
        "no outputs and the output memory is an empty box, so nothing ever reads the results. The tool concludes "
        "the whole write path is useless and deletes it. Verilog: those are the write-address and write-pending "
        "registers in buffer.sv. Fix (row 3): <code>set_dont_touch</code> on <code>u_buffer/u_output_mem</code> in "
        "the script.",
    ("s1_base-p16-t1.5", "compile.log"):
        "Compare with the base run's log: <code>wr_addr_reg</code> and <code>wr_pending_reg</code> are no longer "
        "removed, because the script now keeps the output memory. Everything else is the same RTL.",
    ("s1_base-p16-t1.5", "dc_synth.tcl"):
        "The one change from the staff script is the <code>set_dont_touch [get_cells u_buffer/u_output_mem]</code> "
        "line (staff, Ed #297): keep the output memory, so the tool doesn't delete the write path.",
    ("p16-t1.0", "timing_report_maxsm"):
        "This is the run that showed the Part 2 RTL's limit: at 1.0 ns the slowest timed path misses by 0.36 ns, "
        "so the design can't go much below about 1.36 ns. (And that is only among the paths it timed; the "
        "multiplier paths weren't timed at all.)",
    ("s2_pipeline-p16-t1.5", "power_report"):
        "<b>The confirmation.</b> s2 puts registers (<code>m_q</code>, <code>v_q</code>) right after the memory "
        "outputs. The clock_network group drops from about 101 mW in s1 to about 0.1 mW: those mW were never the "
        "clock, they were the memory-fed multiplier logic the tool couldn't classify.",
    ("s2_pipeline-p16-t1.5", "timing_report_maxsm"):
        "<b>Now the multiplier is timed.</b> It sits between the operand registers (<code>m_q</code>, "
        "<code>v_q</code>) and the product register, so its path has a start and an end. It doesn't fit in "
        "1.5 ns, so the run fails. That's the debt s1's \"timing met\" was hiding.",
    ("s4_mult-p16-t0.8", "timing_report_maxsm"):
        "Look at the port crossing <code>g_pe[0].u_pe/mul_inst[opcode][0]</code>: the path starts at a register "
        "outside the PE (the controller's copy of the instruction, <code>mul_inst</code>), enters the PE, is "
        "decoded, and runs through the multiplier. Retiming can't move a register across a module boundary, so "
        "the tool can't fix this itself. That is the reason for s5: decode inside the PE.",
    ("s5_local-p16-t1.0-l3", "timing_report_maxsm"):
        "Here the worst path is inside a PE. Compare with <b>pe/s5_local-l3-t1.0</b> (log row 10): the same PE "
        "synthesized by itself gets much closer to 1.0 ns. With 16 copies to retime at once, the flat compile "
        "spreads the pipeline registers badly. That comparison is why the team switched to bottom-up synthesis "
        "(synthesize one PE, freeze it, then the chip).",
    ("pe/s5_local-l3-t1.0", "timing_report_maxsm"):
        "One PE by itself. Note the <code>input external delay</code>: in a PE-alone run every PE port is an "
        "input, and the script assumes inputs arrive 3/4 of a period late, which leaves 1/4 of a period for any "
        "logic between an input and the first register.",
    ("pe/s7_isoacc-l3-t1.2", "timing_report_maxsm"):
        "s7 also hid the accumulator from the rounder. The extra gates sit in the rounding loop "
        "(<code>acc</code> → round → <code>acc</code>), which retiming can't break up because it is a feedback "
        "loop, so timing fails by 0.31 ns. s7 was dropped and s8 builds on s6 instead.",
    ("s6_isolate-p16-t1.25-l3-bu", "power_report"):
        "Isolation works in the PE-alone run, but here each PE still uses about 1.44 mW of switching power "
        "instead of the 0.23 predicted. The tool's power estimate toggles every input at random, including reset. "
        "A reset or idle controller sends the PEs all zeros, and all zeros is the encoding of MAC, so the "
        "multipliers stay busy. That is the reason for s8: add the valid bit.",
    ("s8_valid-p16-t1.24-l3-bu", "power_report"):
        "With the valid bit in the isolation condition each PE's counted switching power is about 0.10 mW (it was "
        "1.44 mW in s6). Leakage is now about two thirds of the counted power. FoM 37.5, the first under 100.",
    ("s8_valid-p16-t1.26-l3-bu-gate", "power_report"):
        "Automatic clock gating (<code>-gate_clock</code>) was tried here. Counted switching power went up, "
        "1.98 → 6.87 mW, so it was rejected. The cause was not investigated.",
    ("final-p16-t1.24", "results.txt"):
        "<b>The submission run.</b> A fresh standalone <code>make synthesize</code> of the submission folder, the "
        "way a grader would run it. FoM 40.2 is the number to quote (row 19's 37.5 came from a shared tool "
        "session and did not repeat exactly).",
    ("final-p16-t1.26", "results.txt"):
        "Missed timing by 0.0183 ns, so it doesn't count. The PE stage was aimed at 1.23 ns and landed at "
        "1.2783: the tool's result for the PE jumps around with the target.",
}


# ---------------------------------------------------------------------------------------------------------
# One explainer per file type


def x_results(ctx, here, text, lines):
    r = parse_results(text)
    v = {"look": "key", "concept": "", "verilog": "", "report": ""}
    c = ("These are the four numbers the grade is built from: clock period, worst slack (did it meet the clock?), "
         "area, and power. ")
    if "slack" in r:
        if r["slack"] >= 0:
            c += f"Slack is {r['slack']:+.4f} ns, so timing is met at {r['period']} ns. "
        else:
            c += (f"<b>Slack is {r['slack']:+.4f} ns: timing failed</b>, so this run does not count. The slowest path "
                  f"needs about {r['period'] - r['slack']:.2f} ns (period − slack). ")
    if all(k in r for k in ("switching", "leakage", "internal")):
        p = r["switching"] + r["leakage"]
        c += (f"<br><br><b>Counted power</b> = switching + leakage = {r['switching']:.2f} + {r['leakage']:.2f} = "
              f"<b>{p:.2f} mW</b>. Internal power ({r['internal']:.2f} mW) is not counted (staff, Ed #351), so "
              f"don't use the \"Total Dynamic Power\" line"
              + (f" ({r['dynamic']:.2f} mW, which includes internal)" if "dynamic" in r else "") + ". ")
        row = ctx.row or {}
        try:
            cyc = [int(x) for x in row.get("Cycles 8/16/32", "").split("/")]
        except ValueError:
            cyc = None
        if cyc and len(cyc) == 3 and r.get("period") and r.get("area"):
            T = sum(cyc) * r["period"]
            fom = T ** 2.3 * r["area"] * p * 1e-15
            c += (f"<br><br><b>FoM by hand:</b> T = ({cyc[0]:,} + {cyc[1]:,} + {cyc[2]:,}) cycles × {r['period']} ns "
                  f"= {T:,.0f} ns. FoM = {T:,.0f}<sup>2.3</sup> × {r['area']:,.0f} µm² × {p:.2f} mW × 10⁻¹⁵ "
                  f"≈ <b>{fom:,.1f}</b>"
                  + ("" if r.get("slack", 0) >= 0 else " (would be, if timing had been met)") + ". "
                  "The cycle counts come from simulation, not from this file.")
    if ctx.is_pe:
        c += "<br><br>This is a PE-alone run (one PE, not the chip), so there's no FoM: use it to compare PE designs."
    v["concept"] = c
    v["verilog"] = ("Nothing here points at one line: these are totals for the whole design. To find which "
                    "Verilog causes a number, open the timing report (slack), area_report_hier (area) or "
                    "power_report (power).")
    rep = "<ul>"
    for pat, what in ((r"^\s*slack", "the slack: ≥ 0 means met"), (r"^Total\s+\d", "the power row: internal | "
                       "switching | leakage | total (µW, µW, nW, µW)"), (r"Total cell area", "area in µm²")):
        n = find_line(lines, pat)
        if n:
            rep += f"<li>{jump(n)}: {what}</li>"
    if r.get("err") and r["err"] != "0":
        rep += (f"<li>{jump(2)}: error flag is <b>{esc(r['err'])}</b>. In runs made inside a shared batch session "
                "this 1 was carried over from earlier in the session (no Error lines in this job's own log); a "
                "fresh run shows 0.</li>")
    else:
        rep += f"<li>{jump(2)}: error flag 0 (good)</li>"
    v["report"] = rep + "</ul>"
    return v


def x_timing(ctx, here, text, lines):
    t = parse_timing(text)
    v = {"look": "key"}
    if "startpoint" not in t:
        return {"look": "skip", "concept": "No path in this file.", "verilog": "", "report": ""}
    pts = t["points"]
    c = ("A timing report shows the slowest path: a signal leaves one register on a clock edge, passes through "
         "gates, and must reach the next register before the next clock edge (minus a small setup time). ")
    if "period" in t and "arrival" in t:
        setup = -t.get("setup", 0)
        c += (f"<br><br>Here: it arrives at {t['arrival']:.4f} ns. It must arrive by {t['period']:.4f} − {setup:.4f} "
              f"(setup) = {t.get('required', t['period'] - setup):.4f} ns. Slack = required − arrival = "
              f"<b>{t['slack']:+.4f} ns</b>. ")
        if t["slack"] < 0:
            c += (f"<b>It doesn't fit.</b> This path needs about {t['period'] - t['slack']:.2f} ns, so either the clock "
                  f"gets slower or this logic gets shorter (fewer gates between registers). ")
        else:
            c += ("It fits. A slack near 0 is normal: the tool stops improving once it fits and spends the rest on "
                  "smaller gates. ")
    if t.get("input_delay") is not None:
        c += (f"<br><br>This path starts at an <b>input port</b>, not a register. The script assumes inputs arrive "
              f"{t['input_delay']:.4f} ns late (3/4 of the period), which leaves little time for logic before the "
              f"first register.")
    fam = families(pts)
    fam.pop("register (flip-flop)", None)
    gates = len({n.rsplit("/", 1)[0] for _, n, cell in pts if not re.match(r"S?DFF", cell)})
    if fam:
        c += f"<br><br>Between the two registers it passes through {gates} gates. What they are:<ul>"
        for label, n in sorted(fam.items(), key=lambda x: -x[1]):
            c += f"<li>{n} × {label}</li>"
        c += "</ul>"
        if fam.get("adder bit (full or half adder): the building block of adders and multipliers", 0) >= 3:
            c += "Several adder cells in a row: this path runs through arithmetic (an adder or a multiplier). "
    v["concept"] = c

    # Verilog: where the start and end are
    vv = ""
    files = []
    for key in ("startpoint", "endpoint"):
        f, desc, pieces = where_is(t[key], ctx)
        vv += f"<p><b>{key.capitalize()}</b> <code>{esc(t[key])}</code> is in {esc(desc or 'the design')}.</p>"
        if pieces:
            vv += "<ul>" + "".join(f"<li>{p}</li>" for p in pieces) + "</ul>"
        if f:
            files.append(f)
    if t["ports"]:
        vv += "<p><b>Module boundaries the path crosses</b> (each is a port in your RTL):</p><ul>"
        for n, name, mod in t["ports"][:6]:
            vv += f"<li>{jump(n, f'line {n}')}: <code>{esc(name)}</code> enters <code>{esc(mod)}</code>"
            port = name.split("/")[-1].split("[")[0]
            f = "processing_element.sv" if mod.startswith("processing_element") else (
                "controller.sv" if mod.startswith("controller") else "buffer.sv" if mod.startswith("buffer") else None)
            if f and port not in ("in", "out"):
                hits = code_lines(ctx.rtl_file(f) or "", rf"\b{re.escape(port)}\b", 3)
                vv += show_code(ctx, here, f, hits)
            vv += "</li>"
        vv += "</ul>"
    pe_path = any(f == "processing_element.sv" for f in files)
    names = " ".join(n for _, n, _ in pts)
    if pe_path and ("mult_x" in names or "DP_OP" in names or fam.get(
            "adder bit (full or half adder): the building block of adders and multipliers", 0) >= 3
            or fam.get("carry or general logic (AND-OR-invert); long alternating AOI/OAI chains are an adder's carry", 0) >= 6):
        rf = ctx.rtl_file("processing_element.sv")
        if rf and ctx.step in ("part2", "s1_base") and not ctx.is_pe:
            acc = code_lines(rf, r"\bacc(_next)?\b\s*(<=|=[^=])|function|round_lane\(", 8)
            vv += ("<p><b>Where to look in the RTL.</b> In this RTL the multiplier's inputs come from the memories and "
                   "are not timed, so this path is not the multiplier. It starts and ends at PE registers "
                   "(<code>acc</code> or <code>out</code>, moved by retiming) and runs through an adder chain and a "
                   "choice: the accumulate add, the rounding (RND) or the clamp (OUT). Those lines:</p>"
                   + show_code(ctx, here, "processing_element.sv", acc))
            acc = None
        elif rf:
            mul = code_lines(rf, MUL, 6)
            acc = code_lines(rf, r"\bacc(_next)?\b\s*(<=|=[^=])", 4)
            vv += ("<p><b>Where to look in the RTL.</b> The path is arithmetic inside a PE, so it comes from the "
                   "multiply and accumulate lines. The multiplies:</p>" + show_code(ctx, here, "processing_element.sv", mul))
            if acc:
                vv += "<p>Where <code>acc</code> is written:</p>" + show_code(ctx, here, "processing_element.sv", acc)
            vv += ("<p>Retiming has moved the registers into the middle of this logic, so you can't point at one "
                   "exact line: the path is a slice of the multiply-add between two of those moved registers.</p>")
    for key in ("startpoint", "endpoint"):
        leaf = t[key].split("/")[-1]
        m = re.match(r"(\w+?)_reg", leaf)
        if m and not leaf.startswith("clk_r_REG"):
            f, _, _ = where_is(t[key], ctx)
            fields = re.findall(r"\[([A-Za-z_]\w*)\]", leaf)
            token = fields[-1] if fields else m.group(1)
            rf = ctx.rtl_file(f) if f else None
            if rf:
                vv += (f"<p>Lines in {f} that use <code>{esc(token)}</code>:</p>"
                       + show_code(ctx, here, f, code_lines(rf, rf"\b{re.escape(token)}\b", 4)))
    if ctx.rtl_note:
        vv += f"<p class=small>{esc(ctx.rtl_note)}</p>"
    v["verilog"] = vv
    if not ctx.is_pe and files and "processing_element.sv" not in files and not t["ports"]:
        v["concept"] += ("<br><br><b>The worst path is not in a PE.</b> This is the worst path of the whole chip, so "
                         f"every path through the PEs has at least {t['slack']:+.4f} ns of slack. The PEs are no "
                         "longer the limit in this run.")

    rep = "<ul>"
    if "startpoint_line" in t:
        rep += f"<li>{jump(t['startpoint_line'])}: where the path starts</li>"
    if "endpoint_line" in t:
        rep += f"<li>{jump(t['endpoint_line'])}: where it ends</li>"
    if pts:
        rep += (f"<li>{jump(pts[0][0])} to {jump(pts[-1][0])}: one line per gate. <i>Incr</i> is that gate's delay, "
                f"<i>Path</i> the running total. The cell type in brackets (e.g. <code>FA_X1</code>) says what the "
                f"gate is; <code>_X1</code>/<code>_X2</code>/<code>_X4</code> is its size (bigger = faster, more "
                f"area and power).</li>")
    if "arrival_line" in t:
        rep += f"<li>{jump(t['arrival_line'])}: arrival time</li>"
    if "slack_line" in t:
        rep += f"<li>{jump(t['slack_line'])}: the slack</li>"
    v["report"] = rep + "</ul>"
    if ctx.step in ("part2", "s1_base") and not ctx.is_pe:
        v["concept"] = PART2_UNTIMED + "<br><br>" + v["concept"]
    return v


def x_area_hier(ctx, here, text, lines):
    rows = []
    for i, l in enumerate(lines, 1):
        m = re.match(r"^(\S+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(\S+)\s*$", l)
        if m:
            # (line, instance, absolute total, local combinational, local registers, design name)
            rows.append((i, m.group(1), float(m.group(2)), float(m.group(4)), float(m.group(5)), m.group(7)))
    v = {"look": "key"}
    if not rows:
        return {"look": "skim", "concept": "Area per block.", "verilog": "", "report": ""}
    total = rows[0][2]
    pes = [r for r in rows if r[1].startswith("g_pe[")]
    c = (f"Area is the total size of the gates, in µm². Each row is one block (a module instance). Total: "
         f"<b>{total:,.0f} µm²</b>. ")
    if pes:
        s = sum(r[2] for r in pes)
        c += (f"The {len(pes)} PEs add up to {s:,.0f} µm², <b>{100 * s / total:.1f}%</b> of the chip, about "
              f"{s / len(pes):,.0f} µm² each. So any area change has to happen in the PE, and it counts "
              f"{len(pes)} times. ")
        comb = sum(r[3] for r in pes) / len(pes)
        seq = sum(r[4] for r in pes) / len(pes)
        c += (f"Inside a PE: about {comb:,.0f} µm² of logic gates (\"combinational\") and {seq:,.0f} µm² of "
              f"registers (\"noncombinational\"). ")
    others = [r for r in rows[1:] if not r[1].startswith("g_pe[")]
    if others:
        c += "Other blocks listed: " + ", ".join(f"<code>{esc(r[1])}</code> {r[2]:,.0f} µm²" for r in others[:5]) + ". "
    else:
        c += ("No controller or buffer rows: in this compile the tool dissolved them into <code>top</code>, so their "
              "area is in top's own \"local\" columns. ")
    c += "The memories are empty boxes, so they count as 0."
    v["concept"] = c
    vv = "<ul>"
    vv += f"<li>Rows <code>g_pe[i].u_pe</code> → the PE loop in {ctx.link_rtl(here, 'top.sv')} → " \
          f"{ctx.link_rtl(here, 'processing_element.sv')}. The design name column (e.g. " \
          f"<code>{esc(pes[0][5] if pes else 'processing_element')}</code>) is the module name plus a suffix the " \
          f"tool adds per copy or per parameter.</li>"
    for r in others[:4]:
        inst = r[1].split("/")[-1]
        if inst in INSTANCES and INSTANCES[inst][0]:
            vv += f"<li><code>{esc(r[1])}</code> → {ctx.link_rtl(here, INSTANCES[inst][0])}</li>"
    vv += "</ul>"
    v["verilog"] = vv
    rep = f"<ul><li>{jump(rows[0][0])}: the total</li>"
    if pes:
        rep += f"<li>{jump(pes[0][0])}: first PE row; the <i>Absolute Total</i> column is its area</li>"
    v["report"] = rep + "</ul>"
    return v


def x_area(ctx, here, text, lines):
    v = {"look": "skim"}
    g = lambda pat: (re.search(pat, text) or [None, None])[1]
    seq, comb, area, bb = (g(r"Number of sequential cells:\s+(\d+)"), g(r"Combinational area:\s+([\d.]+)"),
                           g(r"Total cell area:\s+([\d.]+)"), g(r"Macro/Black Box area:\s+([\d.]+)"))
    c = "The area totals without the per-block split (that's area_report_hier). "
    if area:
        c += f"Total {float(area):,.0f} µm². "
    if seq:
        c += (f"{int(seq):,} sequential cells: roughly the number of flip-flops. Retiming can make this larger than "
              f"the number of register bits in the RTL. ")
    if bb is not None:
        c += f"Black box area {bb}: the memories, which don't count."
    v["concept"] = c
    v["verilog"] = "Totals only. Use area_report_hier to see which module the area is in."
    rep = "<ul>"
    for pat, what in ((r"Number of sequential cells", "flip-flop count"), (r"Combinational area", "logic gates"),
                      (r"Noncombinational area", "registers"), (r"Total cell area", "total")):
        n = find_line(lines, pat)
        if n:
            rep += f"<li>{jump(n)}: {what}</li>"
    v["report"] = rep + "</ul>"
    return v


def x_power(ctx, here, text, lines):
    v = {"look": "key"}
    m = re.search(r"^Total\s+([\d.e+-]+) uW\s+([\d.e+-]+) uW\s+([\d.e+-]+) nW", text, re.M)
    groups = []
    for i, l in enumerate(lines, 1):
        g = re.match(r"^(io_pad|memory|black_box|clock_network|register|sequential|combinational)\s+([\d.e+-]+)\s+"
                     r"([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)\s+\(\s*([\d.]+)%\)", l)
        if g:
            groups.append((i, g.group(1), float(g.group(2)), float(g.group(3)), float(g.group(4)), float(g.group(6))))
    c = ("Three kinds of power: <b>switching</b> (charging wires each time a signal flips; counted), <b>leakage</b> "
         "(gates leak a little all the time, even when idle; counted), and <b>internal</b> (inside each gate while "
         "it switches; <i>not</i> counted, staff Ed #351). ")
    if m:
        sw, lk, it = float(m.group(2)) / 1000, float(m.group(3)) / 1e6, float(m.group(1)) / 1000
        c += (f"Here: switching {sw:.2f} mW + leakage {lk:.2f} mW = <b>{sw + lk:.2f} mW counted</b> "
              f"(internal {it:.2f} mW ignored). ")
        if lk > sw:
            c += "Leakage is now bigger than switching: the logic is mostly still, and what's left is the gates just existing. "
    if groups:
        top = max(groups, key=lambda g: g[3])
        tot_sw = sum(g[3] for g in groups) or 1
        c += (f"<br><br>The table splits power by kind of logic. The largest switching share is "
              f"<code>{top[1]}</code>: {top[3] / 1000:.2f} of {tot_sw / 1000:.2f} mW switching. ")
        cn = next((g for g in groups if g[1] == "clock_network"), None)
        if cn and cn[5] > 50 and ctx.step in ("part2", "s1_base"):
            c += "<br><br>" + PART2_CLOCKNET
    v["concept"] = c
    vv = ("Switching power comes from wires that change. In this design almost all of it is the PE multipliers' "
          "wires (see " + ctx.link_rtl(here, "processing_element.sv") + "). ")
    if ctx.step in ("s6_isolate", "s7_isoacc", "s8_valid"):
        rf = ctx.rtl_file("processing_element.sv")
        hits = code_lines(rf, r"do_mul|opd_valid|isolat", 6) if rf else []
        vv += ("From s6 on the PE holds the multiplier inputs still (loads zeros) unless the instruction really "
               "multiplies, so those wires stop flipping. The condition is here:" + show_code(ctx, here,
                                                                                            "processing_element.sv", hits))
    elif ctx.step in ("part2", "s1_base"):
        vv += ("Here the multiplier's inputs come straight from the memories and change every cycle, whatever "
               "the instruction is.")
    v["verilog"] = vv
    rep = "<ul>"
    if m:
        n = find_line(lines, r"^Total\s+[\d.e+-]+ uW")
        rep += f"<li>{jump(n)}: the totals row (internal µW | switching µW | leakage nW | total µW)</li>"
    n = find_line(lines, r"Total Dynamic Power")
    if n:
        rep += f"<li>{jump(n)}: \"Total Dynamic Power\" = internal + switching. <b>Not</b> the number to use.</li>"
    for g in groups:
        if g[5] >= 5:
            rep += f"<li>{jump(g[0])}: <code>{g[1]}</code>, {g[5]:.1f}% of total power</li>"
    n = find_line(lines, r"PWR-41[45]")
    if n:
        rep += (f"<li>{jump(n)}: the warnings at the top mean the tool guessed how often signals change (every input "
                f"random), because no simulation activity file was given. Same in every run.</li>")
    v["report"] = rep + "</ul>"
    return v


def x_compile_log(ctx, here, text, lines):
    v = {"look": "skim"}
    errors = [(i, l) for i, l in enumerate(lines, 1) if l.startswith("Error")]
    codes = {}
    for i, l in enumerate(lines, 1):
        for code in re.findall(r"\(([A-Z]+-\d+)\)\s*$", l):
            if l.startswith(("Warning", "Information", "Error")):
                codes.setdefault(code, []).append(i)
    c = ("The tool's full diary of the run: reading the RTL, building registers, optimizing, and the short reports. "
         "It's long, so search it instead of reading it. ")
    if "SEC-50" in codes:
        v["look"] = "key"
        c += "<br><br><b>This run never compiled: no license was free (SEC-50).</b> Its reports are not results. "
    if errors:
        c += f"<br><br><b>{len(errors)} Error line(s).</b> "
        v["look"] = "key"
    else:
        c += "No Error lines. "
    # Inferred registers
    infer = []
    for m in re.finditer(r"Inferred memory devices in process\s+in routine (\S+) line (\d+) in file\s+'([^']+)'\.", text):
        ln = text[:m.start()].count("\n") + 1
        rows = []
        for l in lines[ln + 5: ln + 40]:
            if l.startswith("==="):
                break
            mm = re.match(r"\|\s+(\S+)\s+\|\s+(\S+)\s+\|\s+(\d+)\s+\|", l)
            if mm:
                rows.append((mm.group(1), mm.group(2), int(mm.group(3))))
        infer.append((ln, m.group(1), int(m.group(2)), Path(m.group(3)).name, rows))
    latches = [(ln, r, f, rows) for ln, r, n, f, rows in infer for x in rows if x[1] == "Latch"]
    removed = {}
    for i, l in enumerate(lines, 1):
        mm = re.search(r"The register '([^']+?)(\[\d+\])*' (is a constant and )?will be removed", l)
        if mm:
            removed.setdefault((mm.group(1), bool(mm.group(3))), []).append(i)
    if latches or "ELAB-974" in codes:
        c += ("<br><br><b>Latches.</b> An <code>always_comb</code> block didn't set its outputs in every case, so the "
              "tool built latches (registers that hold their old value). In this design they're in the "
              "<code>vector_decoder</code> and then removed as unused (see the removed list), so they cost nothing, "
              "but in general a latch warning means a missing default. ")
    v["concept"] = c

    vv = ""
    if infer:
        vv += ("<p><b>Every register the tool built, and the RTL line it came from</b> (the \"Inferred memory "
               "devices\" tables). This is the most direct link from the tool back to your Verilog:</p><ul>")
        for ln, routine, n, f, rows in infer:
            regs = ", ".join(f"<code>{esc(r[0])}</code> ({r[2]}{' latch' if r[1] == 'Latch' else ''})" for r in rows[:6])
            more = f" +{len(rows) - 6} more" if len(rows) > 6 else ""
            vv += (f"<li>{jump(ln, f'log {ln}')} → {ctx.link_rtl(here, f, n, f'{f}:{n}')} "
                   f"(<code>{esc(routine)}</code>): {regs}{more}</li>")
        vv += ("</ul><p class=small>The tool names a register after its RTL signal plus <code>_reg</code>. Width is "
               "in bits. After retiming most of these disappear into <code>clk_r_REG…</code> names.</p>")
    if removed:
        vv += "<p><b>Registers the tool deleted</b>:</p><ul>"
        for (name, const), ls in sorted(removed.items(), key=lambda x: x[1][0]):
            inst = name.split("/")
            f = None
            for p in inst[:-1]:
                if p in INSTANCES:
                    f = INSTANCES[p][0]
            sig = inst[-1].replace("_reg", "")
            why = "can never change (a constant)" if const else "nothing reads it"
            link_txt = ""
            rf = ctx.rtl_file(f) if f else None
            if rf:
                hits = code_lines(rf, rf"\b{re.escape(sig)}\b", 1)
                if hits:
                    link_txt = " → " + ctx.link_rtl(here, f, hits[0][0], f"{f}:{hits[0][0]}")
            vv += f"<li>{jump(ls[0], f'log {ls[0]}')}: <code>{esc(name)}</code>, {len(ls)} bit(s), {why}{link_txt}</li>"
        vv += "</ul>"
    if ctx.rtl_note:
        vv += f"<p class=small>{esc(ctx.rtl_note)}</p>"
    v["verilog"] = vv or "No register tables in this log."

    rep = "<ul>"
    for i, l in errors[:5]:
        rep += f"<li>{jump(i)}: <code>{esc(l[:120])}</code></li>"
    for code in sorted(codes, key=lambda k: -len(codes[k])):
        meaning = WARN_MEANING.get(code)
        if meaning:
            rep += f"<li>{jump(codes[code][0], code)} × {len(codes[code])}: {meaning}</li>"
    rest = [k for k in codes if k not in WARN_MEANING]
    if rest:
        rep += "<li>Others: " + ", ".join(f"{jump(codes[k][0], k)} × {len(codes[k])}" for k in rest[:12]) + "</li>"
    v["report"] = rep + "</ul>"
    return v


def x_design_check(ctx, here, text, lines):
    v = {"look": "skim"}
    c = "check_design is a lint pass: it lists cells that drive nothing, designs with no outputs, empty boxes. "
    rep = "<ul>"
    for i, l in enumerate(lines, 1):
        mm = re.search(r"\(([A-Z]+-\d+)\)\s*$", l)
        if mm and l.startswith(("Warning", "Information")):
            rep += f"<li>{jump(i)}: {WARN_MEANING.get(mm.group(1), esc(mm.group(1)))}</li>"
    if "u_output_mem' does not drive" in text:
        v["look"] = "key" if ctx.step in ("part2", "s1_base") else "skim"
        c += ("<br><br><b>\"u_output_mem does not drive any nets\"</b>: the output memory's outputs go nowhere (top has "
              "no outputs). That's why, without <code>set_dont_touch</code>, the tool deletes it and the write path "
              "that feeds it.")
    v["concept"] = c
    v["verilog"] = (f"The memories are instantiated in {ctx.link_rtl(here, 'buffer.sv')} (<code>u_matrix_mem</code>, "
                    f"<code>u_vector_mem</code>, <code>u_output_mem</code>). In synthesis they're empty boxes.")
    v["report"] = rep + "</ul>"
    return v


def x_qor(ctx, here, text, lines):
    v = {"look": "skim"}
    g = lambda pat: (re.search(pat, text) or [None, None])[1]
    lv, cp, sl, tns, nv, wall = (g(r"Levels of Logic:\s+([\d.]+)"), g(r"Critical Path Length:\s+([\d.]+)"),
                                 g(r"Critical Path Slack:\s+(-?[\d.]+)"), g(r"Total Negative Slack:\s+(-?[\d.]+)"),
                                 g(r"No\. of Violating Paths:\s+([\d.]+)"), g(r"Overall Compile Wall Clock Time:\s+([\d.]+)"))
    c = "Quality of results: the timing, cell counts and area on one page. "
    if lv:
        c += f"The worst path goes through {float(lv):.0f} levels of logic (gates in a row). "
    if nv is not None:
        n = float(nv)
        c += (f"<b>{n:.0f} violating paths</b>" + (f", total negative slack {tns} ns" if n else "") + ". " +
              ("One bad path and thousands of bad paths are very different problems: this number tells you which. "
               if n else "Nothing fails. "))
    if wall:
        c += f"The compile took {float(wall) / 60:.0f} minutes of wall-clock time."
    v["concept"] = c
    v["verilog"] = "Summary numbers only; the timing and area reports point at the RTL."
    rep = "<ul>"
    for pat, what in ((r"Levels of Logic", "gates in a row on the worst path"), (r"Critical Path Slack", "worst slack"),
                      (r"No\. of Violating Paths", "how many paths fail"), (r"Leaf Cell Count", "number of gates"),
                      (r"Sequential Cell Count", "flip-flops"), (r"Nets With Violations",
                      "electrical rule warnings (this flow ignores them)"),
                      (r"Overall Compile Wall Clock Time", "run time in seconds")):
        n = find_line(lines, pat)
        if n:
            rep += f"<li>{jump(n)}: {what}</li>"
    v["report"] = rep + "</ul>"
    return v


def x_tcl(ctx, here, text, lines, prev_tcl):
    v = {"look": "skim"}
    c = ("The script Design Compiler ran: which files to read, the clock, the rules for inputs, how hard to "
         "optimize, and which reports to write. ")
    rep = "<ul>"
    for pat, what in ((r"^\s*create_clock", "the clock period"),
                      (r"^\s*set_input_delay.*3/4", "inputs arrive 3/4 of a period late"),
                      (r"^\s*set_dont_touch \[get_cells u_buffer/u_output_mem\]", "keep the output memory"),
                      (r"^\s*current_design \$PE_DESIGN", "bottom-up stage 1: synthesize the PE by itself"),
                      (r"^\s*set_dont_touch \[get_designs", "bottom-up stage 2: freeze the finished PE"),
                      (r"compile_ultra", "the compile command (<code>-retime</code> lets it move registers)"),
                      (r"^\s*set_max_area", "keep shrinking area"),
                      (r"redirect \"reports/timing_report_maxsm\"", "where the timing report is written")):
        for i, l in enumerate(lines, 1):
            if re.search(pat, l):
                rep += f"<li>{jump(i)}: {what}</li>"
                break
    v["report"] = rep + "</ul>"
    if "current_design $PE_DESIGN" in text:
        c += ("<br><br>This is the <b>bottom-up</b> script: it synthesizes one PE first (with the staff's rules), "
              "freezes it, then synthesizes the chip around 16 (or 64) copies of it. That avoided the flat compile's "
              "problem of retiming 16 copies at once.")
    if prev_tcl:
        name, ptext = prev_tcl
        d = list(difflib.unified_diff(ptext.splitlines(), lines, n=0, lineterm=""))
        if not d:
            c += f"<br><br>Same script as the previous run in the log ({esc(name)})."
        else:
            v["look"] = "key"
            added = sum(1 for l in d if l.startswith("+") and not l.startswith("+++"))
            c += (f"<br><br><b>Changed since the previous run in the log</b> ({esc(name)}): {added} line(s) added or "
                  f"changed. The diff is under Verilog below.")
            v["diff"] = d
    v["concept"] = c
    v["verilog"] = "The script doesn't contain your design; it lists the RTL files to read (see <code>file_list</code>)."
    return v


def render_diff(d, limit=90):
    out, new_ln = [], 0
    for l in d[2:]:
        if l.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", l)
            new_ln = int(m.group(1)) if m else 0
            out.append(f"<span class=dh>{esc(l)}</span>")
        elif l.startswith("+"):
            out.append(f"<a class=da href='#L{new_ln}'>{esc(l)}</a>")
            new_ln += 1
        elif l.startswith("-"):
            out.append(f"<span class=dd>{esc(l)}</span>")
        else:
            out.append(esc(l))
            new_ln += 1
        if len(out) >= limit:
            out.append("<span class=dh>… (diff cut short)</span>")
            break
    return "<pre class=diff>" + "\n".join(out) + "</pre>"


def x_rtl(ctx, here, name, text, lines):
    v = {"look": "skim"}
    role = MODULE_ROLE.get(name, "")
    c = role
    step = ctx.step
    prev = PREV_STEP.get(step)
    d = None
    if prev:
        pf = STEPS / prev / "logical" / name
        if name == "defines.sv":
            pf = None
        if pf and pf.exists():
            d = list(difflib.unified_diff(pf.read_text(errors="replace").splitlines(), lines, n=1, lineterm=""))
            if d:
                v["look"] = "key"
                c += (f"<br><br><b>Changed in this step</b> ({esc(STEP_INFO.get(step, (step,))[0])}), compared with "
                      f"{esc(prev)}. Red lines were removed, green lines added; click a green line to jump to it.")
                v["diff"] = d
            else:
                c += f"<br><br>Unchanged from {esc(prev)}: this step didn't touch this file."
    elif step in ("part2", "s1_base"):
        c += "<br><br>This is the Part 2 RTL, the starting point of every change."
    v["concept"] = c
    def scan(pattern, limit):
        rx = re.compile(pattern)
        hits = [(i, l.strip()) for i, l in enumerate(lines, 1)
                if rx.search(strip_index(l.split("//")[0]) if pattern == MUL else l.split("//")[0])]
        return "<ul class=hits>" + "".join(f"<li>{jump(n)} <code class=snip>{esc(t[:100])}</code></li>"
                                           for n, t in hits[:limit]) + "</ul>"

    vv = ""
    if name == "processing_element.sv":
        vv += ("<p>The multiplies (what the timing and power reports mostly point at):</p>"
               + scan(MUL, 8)
               + "<p>The registers (<code>always_ff</code> blocks). Before retiming, every timed path starts and "
                 "ends at one of these:</p>" + scan(r"always_ff", 8))
    elif name in ("controller.sv", "buffer.sv", "top.sv"):
        vv += ("<p>Registers and sub-block instances (what report names like <code>u_controller/…_reg</code> "
               "point at):</p>" + scan(r"always_ff|^\s*\w+\s*(#\(.*\))?\s+u_\w+\s*\(", 10))
    v["verilog"] = vv or "See the file on the left."
    rep = ("Reports never show this file directly. They show the gates and registers the tool built from it, named "
           "after its instance (<code>g_pe[i].u_pe</code>, <code>u_controller</code>, <code>u_buffer</code>) and its "
           "register names plus <code>_reg</code>. The compile.log's \"Inferred memory devices\" tables give the "
           "exact line each register came from.")
    if ctx.rtl_note:
        rep += f"<br><br>{esc(ctx.rtl_note)}"
    v["report"] = rep
    return v


def x_generic(ctx, here, name, text, lines):
    known = {
        "error_checking_report": ("skip", "The result of <code>check_error</code>: 0 means no errors in this session. "
                                  "A 1 in batch-session runs was carried over from earlier jobs in the same session."),
        "design_report": ("skip", "Library, operating conditions and wire-load model. The same in every run; you "
                          "rarely need it."),
        "timing_top20": ("skim", "The 20 worst paths, not just the worst one. Useful to see whether one path or many "
                         "are near the limit, and in which blocks."),
        "power_nets": ("skim", "The nets (wires) with the most switching power, worst first. A net name like "
                       "<code>pe_inst_valid</code> or <code>vector_data[25]</code> is an RTL signal; <code>n159</code> "
                       "is a wire the tool made. The <code>d</code> attribute means default (guessed) activity."),
        "power_report_hier": ("skim", "Power per block, like area_report_hier but for power. Look at the "
                              "<code>g_pe[i].u_pe</code> rows."),
        "pe_alone_timing": ("skim", "Bottom-up stage 1: the timing of one PE synthesized by itself, before the chip "
                            "is put together. Its inputs carry the 3/4-period input delay."),
        "pe_alone_area": ("skim", "Bottom-up stage 1: the area of one PE by itself."),
        "pe_alone_power": ("skim", "Bottom-up stage 1: the power of one PE by itself."),
        "pe_alone_power_nets": ("skim", "Bottom-up stage 1: the busiest nets of one PE by itself."),
        "area_report_pe0": ("skip", "Meant to report PE 0's area, but the command failed (<code>unknown option "
                            "'-levels'</code>), so the file holds only error messages. Ignore it."),
        "summary.txt": ("skim", "One line per run: run time, slack, area, power, FoM. Some runs appear twice because "
                        "they failed (license) and were rerun. docs/experiments.md is the authoritative table."),
        "README.md": ("skim", "How runs get copied here."),
        "top.mapped.v": ("skim", "The gate-level netlist: your design after synthesis, as thousands of library cells "
                         "wired together. Names here match the timing report's names."),
    }
    look, c = known.get(name, ("skim", ""))
    return {"look": look, "concept": c, "verilog": "", "report": ""}


# ---------------------------------------------------------------------------------------------------------


def explain_file(ctx, rel, here, prev_tcl=None):
    """HTML for the right-hand panel of one file page."""
    path = RUNS / rel
    name = path.name
    text = path.read_text(errors="replace")
    lines = text.splitlines()
    if ctx is None:
        v = x_generic(None, here, name, text, lines)
        return panel_html(None, name, v, None)
    inner = str(rel)[len(ctx.run) + 1:]
    if name == "results.txt":
        v = x_results(ctx, here, text, lines)
    elif name in ("timing_report_maxsm", "pe_alone_timing", "timing_top20"):
        v = x_timing(ctx, here, text, lines)
        if name != "timing_report_maxsm":
            v["look"] = "skim"
            v["concept"] = x_generic(ctx, here, name, text, lines)["concept"] + "<br><br>First path in it:<br>" + v["concept"]
    elif name == "area_report_hier":
        v = x_area_hier(ctx, here, text, lines)
    elif name in ("area_report", "pe_alone_area"):
        v = x_area(ctx, here, text, lines)
    elif name in ("power_report", "pe_alone_power"):
        v = x_power(ctx, here, text, lines)
        if ctx.is_pe or name == "pe_alone_power":
            v["concept"] += "<br><br>This is one PE by itself, so multiply by the PE count for a rough chip figure."
    elif name == "compile.log":
        v = x_compile_log(ctx, here, text, lines)
    elif name == "design_check":
        v = x_design_check(ctx, here, text, lines)
    elif name == "qor_report":
        v = x_qor(ctx, here, text, lines)
    elif name == "dc_synth.tcl":
        v = x_tcl(ctx, here, text, lines, prev_tcl)
    elif inner.startswith("logical/") or name == "defines.sv":
        v = x_rtl(ctx, here, name, text, lines)
    else:
        v = x_generic(ctx, here, name, text, lines)
    hand = HAND.get((ctx.run, name))
    if hand:
        v["look"] = "key"
        v["hand"] = hand
    return panel_html(ctx, name, v, here)


LOOK_LABEL = {"key": ("★ Look here", "key"), "skim": ("Worth a skim", "skim"), "skip": ("Routine: skip", "skip")}


def context_head(ctx):
    if ctx is None:
        return ""
    s = "<div class=ctx>"
    if ctx.row:
        s += (f"<div><b>Run {esc(ctx.run)}</b> · log row {esc(ctx.row['#'])}"
              + (f" · {esc(ctx.phase)}" if ctx.phase else "") + "</div>"
              f"<div class=small>{md(ctx.row['Change'])}</div>")
    else:
        s += f"<div><b>Run {esc(ctx.run)}</b> · not in the log table</div>"
    info = STEP_INFO.get(ctx.step)
    if info:
        s += f"<div class=small>RTL: {esc(info[0])} · <a href='{L08}#{info[1]}'>Lecture 08 section</a></div>"
    return s + "</div>"


def panel_html(ctx, name, v, here):
    label, cls = LOOK_LABEL.get(v.get("look", "skim"))
    s = context_head(ctx)
    s += f"<div class='look {cls}'>{label}</div>"
    if v.get("hand"):
        s += f"<div class=hand>{v['hand']}</div>"
    for key, title in (("concept", "Concept"), ("verilog", "In the Verilog"), ("report", "In this file")):
        body = v.get(key)
        if key == "verilog" and v.get("diff"):
            body = (body or "") + render_diff(v["diff"])
        if body:
            s += f"<section><h3>{title}</h3><div>{body}</div></section>"
    if ctx and ctx.notes:
        s += "<details><summary>What the log says about this run</summary>"
        s += "".join(f"<div class=note>{n}</div>" for n in ctx.notes) + "</details>"
    s += (f"<div class=small style='margin-top:12px'>How to read every report: "
          f"<a href='{L07}'>Lecture 07</a></div>")
    return s


def explain_run_folder(ctx):
    """Panel for a run's folder page: what the run was for and what to open first."""
    s = context_head(ctx)
    s += ("<section><h3>Read in this order</h3><ol>"
          "<li><b>results.txt</b>: did it meet timing, and what's the FoM?</li>"
          "<li><b>compile.log</b>: errors, latches, deleted registers, and which RTL line each register came from</li>"
          "<li><b>reports/timing_report_maxsm</b>: the slowest path, and where it is in the RTL</li>"
          "<li><b>reports/area_report_hier</b>: which block is big</li>"
          "<li><b>reports/power_report</b>: what kind of logic uses the power</li>"
          "<li><b>logical/</b>: the RTL this run used (each file's panel shows what changed in this step)</li></ol>"
          "</section>")
    if ctx.notes:
        s += "<section><h3>What the log says</h3>" + "".join(f"<div class=note>{n}</div>" for n in ctx.notes) + "</section>"
    return s


def parse_notes(log_text):
    """Note bullets below the run table, each with the rows and steps it talks about."""
    body = log_text.split("Notes per experiment", 1)[-1]
    bullets, cur = [], None
    for line in body.splitlines():
        if line.startswith("- "):
            cur = [line[2:]]
            bullets.append(cur)
        elif cur is not None and (line.startswith("  ") or not line.strip()):
            cur.append(line)
    out = []
    for b in bullets:
        text = "\n".join(b).strip()
        head = re.match(r"\*\*(.+?)\*\*", text)
        head = head.group(1) if head else text[:80]
        rows = set()
        for a, z in re.findall(r"#(\d+)(?:\s*to\s*#?(\d+))?", head):
            rows.update(range(int(a), int(z or a) + 1))
        for a, z in re.findall(r"[Rr]ows? (\d+)(?:\s*(?:to|and)\s*(\d+))?", head):
            rows.update(range(int(a), int(z or a) + 1))
        steps = set()
        for a, z in re.findall(r"\bs(\d)(?:\s*(?:to|and)\s*s(\d))?", head):
            steps.update(range(int(a), int(z or a) + 1))
        final = bool(re.search(r"Final design|official VCS", head))
        html_ = "<p>" + md(re.sub(r"\s*\n\s*", " ", text)).replace(" - ", "<br>• ") + "</p>"
        out.append({"rows": rows, "steps": steps, "final": final, "html": html_})
    return out


def notes_for(notes, row_num, run):
    name = Path(run).name
    m = re.match(r"s(\d)_", name)
    step = int(m.group(1)) if m else None
    out = []
    for n in notes:
        if row_num is not None and row_num in n["rows"]:
            out.append(n["html"])
        elif step is not None and step in n["steps"] and not n["rows"]:
            out.append(n["html"])
        elif n["final"] and (name.startswith("final") or step == 8):
            out.append(n["html"])
    return out
