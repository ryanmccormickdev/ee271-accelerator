"""Standard cells as transistor netlists, and a switch-level evaluator that checks them.

Every cell is written ONCE, as stages of pull-up / pull-down networks (plus transmission gates
for the flip-flops). Everything the page shows for a cell is derived from that one definition:

  * the transistor schematic            (schematic.py)
  * the stick diagram                   (sticks.py)
  * which transistors conduct for which inputs, and the truth table (this file)

`check_cell` evaluates the transistor network for every input combination (and, for the
flip-flops, every reachable state and every single-input change) and compares it with an
independent reference function. build.py stops if any cell fails.

Pin names follow the NanGate Open Cell Library (A1/A2 -> ZN, CI/CO, CK, RN ...), because those are
the pin names in the timing report. Stdlib only.
"""
import itertools

VDD, GND = "VDD", "GND"


def S(*xs):
    """Transistors (or sub-networks) in series."""
    return ("S",) + xs


def P(*xs):
    """Transistors (or sub-networks) in parallel."""
    return ("P",) + xs


class T:
    """One transistor. kind is 'p' (conducts when its gate is 0) or 'n' (conducts when its gate is 1)."""

    def __init__(self, name, kind, gate, a, b, stage):
        self.name, self.kind, self.gate, self.a, self.b, self.stage = name, kind, gate, a, b, stage

    def nets(self):
        return (self.a, self.b)

    def __repr__(self):
        return f"{self.name}({self.kind} g={self.gate} {self.a}-{self.b})"


class Cell:
    """stages: list of
         ("gate", out, pull_up_expr, pull_down_expr, caption)
         ("tg",   a, b, n_gate, p_gate, caption)            transmission gate between nets a and b
       place: groups of stage numbers whose gates the stick diagram may interleave (a latch is
             drawn as one block: its transmission gate, inverter and keeper share diffusion)
       fn:   combinational reference, fn(**inputs) -> {output: 0/1}
       seq:  for flip-flops, a function (model_state, old_inputs, new_inputs) -> model_state
             where model_state is the value of Q.
    """

    def __init__(self, name, title, inputs, outputs, stages, fn=None, seq=None, family="", liberty=None, place=None):
        self.name, self.title, self.inputs, self.outputs = name, title, list(inputs), list(outputs)
        self.stage_defs, self.fn, self.seq, self.family = stages, fn, seq, family
        self.liberty = liberty or name + "_X1"
        # which stages the stick diagram may interleave (default: none, each stage is its own block)
        self.place = place or [[k] for k in range(len(stages))]
        self.trans = []          # all transistors, in creation order
        self.stages = []         # per stage: dict(kind, caption, out/a/b, pu, pd) with expanded trees
        self._n_auto = 0
        self._count = {"p": 0, "n": 0}
        for k, sd in enumerate(stages):
            if sd[0] == "gate":
                _, out, pu, pd, caption = sd
                pu_tree = self._expand(pu, VDD, out, "p", k)
                pd_tree = self._expand(pd, out, GND, "n", k)
                self.stages.append(dict(kind="gate", out=out, pu=pu_tree, pd=pd_tree, caption=caption))
            elif sd[0] == "tg":
                _, a, b, ng, pg, caption = sd
                tree = dict(type="P", top=a, bot=b, kids=[self._leaf("p", pg, a, b, k), self._leaf("n", ng, a, b, k)])
                self.stages.append(dict(kind="tg", a=a, b=b, tree=tree, caption=caption))
            else:
                raise ValueError(sd[0])
        # every net, in a stable order: rails, inputs, then nets in the order the stages make them
        seen = [VDD, GND] + self.inputs
        for t in self.trans:
            for n in (t.a, t.b, t.gate):
                if n not in seen:
                    seen.append(n)
        self.nets = seen
        self.sources = {VDD, GND} | set(self.inputs)
        # nets whose value matters: the outputs and every net that drives a transistor gate
        self.important = [n for n in self.nets
                          if n not in self.sources and (n in self.outputs or any(t.gate == n for t in self.trans))]
        for n in self.outputs:
            if n not in self.nets:
                raise ValueError(f"{name}: output {n} is not a net")
        for t in self.trans:
            if t.gate in (VDD, GND):
                raise ValueError(f"{name}: gate tied to a rail")

    # ---- expanding a series/parallel expression into transistors and nets
    def _leaf(self, kind, gate, top, bot, stage):
        self._count[kind] += 1
        t = T(("P" if kind == "p" else "N") + str(self._count[kind]), kind, gate, top, bot, stage)
        self.trans.append(t)
        return dict(type="T", t=t, top=top, bot=bot)

    def _expand(self, expr, top, bot, kind, stage):
        if isinstance(expr, str):
            return self._leaf(kind, expr, top, bot, stage)
        op, kids = expr[0], expr[1:]
        if op == "P":
            return dict(type="P", top=top, bot=bot, kids=[self._expand(k, top, bot, kind, stage) for k in kids])
        if op == "S":
            out, cur = [], top
            for i, k in enumerate(kids):
                if i == len(kids) - 1:
                    nxt = bot
                else:
                    self._n_auto += 1
                    nxt = f"n{self._n_auto}"
                out.append(self._expand(k, cur, nxt, kind, stage))
                cur = nxt
            return dict(type="S", top=top, bot=bot, kids=out)
        raise ValueError(op)

    def netlist(self):
        """The reference netlist as a sorted list of (kind, gate, frozenset of the two channel nets)."""
        return sorted((t.kind, t.gate, tuple(sorted(t.nets()))) for t in self.trans)


# ------------------------------------------------------------------ switch-level evaluation
class EvalError(Exception):
    pass


def _resolve(cell, vals):
    """One pass: which value does every net get from the transistors that conduct right now?
    Returns (resolved, driven). driven[net] says whether the net reaches a rail or an input through
    conducting transistors. resolved[net] is 0 or 1 for a driven net, 'X' if two different sources
    are connected together (a short or a fight), and the net's own old charge if it is not driven."""
    parent = {n: n for n in cell.nets}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for t in cell.trans:
        on = (vals[t.gate] == 1) if t.kind == "n" else (vals[t.gate] == 0)
        if on:
            ra, rb = find(t.a), find(t.b)
            if ra != rb:
                parent[ra] = rb
    groups = {}
    for n in cell.nets:
        groups.setdefault(find(n), []).append(n)
    resolved, driven = {}, {}
    for members in groups.values():
        src = {vals[m] for m in members if m in cell.sources}
        for m in members:
            driven[m] = bool(src)
            resolved[m] = "X" if len(src) > 1 else (next(iter(src)) if src else vals[m])
    return resolved, driven


def _conducts(tree, vals):
    if tree["type"] == "T":
        t = tree["t"]
        return (vals[t.gate] == 1) if t.kind == "n" else (vals[t.gate] == 0)
    kids = [_conducts(k, vals) for k in tree["kids"]]
    return all(kids) if tree["type"] == "S" else any(kids)


def _break_fight(cell, vals, bad):
    """Right after a clock edge a flip-flop has a short, real overlap: the clock inverter has not
    switched yet, so a transmission gate and a keeper drive the same node for a moment. The real
    circuit gets out of it when the earlier stage (the clock inverter) finishes switching. Do the
    same here: find the first stage whose output is caught in the fight and whose own pull-up or
    pull-down, taken alone, says its output should change, and let it change. Only the settled
    result is ever checked or shown, and a settled result may not contain a fight."""
    for st in cell.stages:
        if st["kind"] != "gate" or st["out"] not in bad:
            continue
        up, down = _conducts(st["pu"], vals), _conducts(st["pd"], vals)
        if up != down and vals[st["out"]] != int(up):
            vals[st["out"]] = int(up)
            return True
    return False


def settle(cell, inputs, prev=None, fill=0):
    """Apply `inputs` and let the network settle, one net at a time in stage order (so a stage sees
    the new value of the stages before it). A net that is not driven keeps its old charge.
    Returns (values, conducting transistor names); an undriven net's value is None in the result.
    Raises EvalError if any net is driven two ways, or if a net that matters (an output, or a net
    that drives a transistor gate) is left undriven: a static cell never does either."""
    vals = {n: fill for n in cell.nets}
    if prev is not None:
        vals.update({n: v for n, v in prev.items() if v is not None})
    vals[VDD], vals[GND] = 1, 0
    for k, v in inputs.items():
        vals[k] = int(v)
    for _ in range(40 * len(cell.nets)):
        resolved, driven = _resolve(cell, vals)
        for n in cell.nets:
            if n in cell.sources:
                continue
            if resolved[n] in (0, 1) and resolved[n] != vals[n]:
                vals[n] = resolved[n]
                break
        else:
            bad = [n for n in cell.nets if resolved[n] == "X"]
            if bad and _break_fight(cell, vals, bad):
                continue
            if bad:
                raise EvalError(f"{cell.name}: nets {bad} are driven two ways with inputs {inputs}")
            floating = [n for n in cell.important if not driven[n]]
            if floating:
                raise EvalError(f"{cell.name}: nets {floating} are left floating with inputs {inputs}")
            on = [t.name for t in cell.trans
                  if ((vals[t.gate] == 1) if t.kind == "n" else (vals[t.gate] == 0))]
            return {n: (vals[n] if driven[n] else None) for n in cell.nets}, on
    raise EvalError(f"{cell.name}: does not settle with inputs {inputs}")


def check_cell(cell):
    """Switch-level check of one cell against its reference. Returns the state table the page uses:
       states: list of dict(inputs, vals, on); trans[state][input index] = state after toggling that
       input; init = index of the starting state; and how many cases were checked."""
    states, index, trans = [], {}, []

    def key(vals):
        return tuple(vals[n] for n in cell.nets)

    def add(vals, on):
        k = key(vals)
        if k not in index:
            index[k] = len(states)
            states.append(dict(vals=dict(vals), on=list(on)))
            trans.append(None)
        return index[k]

    n_checked = 0
    if cell.fn is not None:
        # combinational: every input combination, from two different histories (all internal nets
        # 0, all internal nets 1). The result must be the reference function and must not depend
        # on the history.
        for bits in itertools.product((0, 1), repeat=len(cell.inputs)):
            ins = dict(zip(cell.inputs, bits))
            a, on_a = settle(cell, ins, fill=0)
            b, on_b = settle(cell, ins, fill=1)
            if a != b:
                raise EvalError(f"{cell.name}: result depends on history with inputs {ins}")
            want = cell.fn(**ins)
            for o in cell.outputs:
                if a[o] != int(bool(want[o])):
                    raise EvalError(f"{cell.name}: {o}={a[o]} but the reference says {int(bool(want[o]))} for {ins}")
            add(a, on_a)
            n_checked += 1
        # toggling one input from any state must land on the state of the new input combination
        for i, st in enumerate(states):
            row = []
            for name in cell.inputs:
                ins = {k: st["vals"][k] for k in cell.inputs}
                ins[name] ^= 1
                v, on = settle(cell, ins, prev=st["vals"])
                j = index.get(key(v))
                if j is None:
                    raise EvalError(f"{cell.name}: toggling {name} reaches an unknown state")
                row.append(j)
            trans[i] = row
        init = 0
    else:
        # sequential: start from every input combination and both fills, then explore every
        # single-input change from every state reached. After each change Q must be what the
        # behavioural model says.
        q = cell.outputs[0]
        todo = []
        for bits in itertools.product((0, 1), repeat=len(cell.inputs)):
            ins = dict(zip(cell.inputs, bits))
            for fill in (0, 1):
                try:
                    v, on = settle(cell, ins, fill=fill)
                except EvalError:
                    continue                     # an impossible starting charge, not a reachable state
                if key(v) not in index:
                    todo.append(add(v, on))
        if not todo:
            raise EvalError(f"{cell.name}: no consistent starting state")
        while todo:
            i = todo.pop()
            st = states[i]
            row = []
            for name in cell.inputs:
                old = {k: st["vals"][k] for k in cell.inputs}
                new = dict(old)
                new[name] ^= 1
                v, on = settle(cell, new, prev=st["vals"])
                want = cell.seq(st["vals"][q], old, new)
                if v[q] != want:
                    raise EvalError(f"{cell.name}: Q={v[q]} but the model says {want} going {old} -> {new}")
                if "QN" in cell.outputs and v["QN"] != 1 - v[q]:
                    raise EvalError(f"{cell.name}: QN is not the inverse of Q going {old} -> {new}")
                n_checked += 1
                known = key(v) in index
                j = add(v, on)
                if not known:
                    todo.append(j)
                row.append(j)
            trans[i] = row
        # start the page in a quiet state: clock low, D low, reset released, Q = 0
        init = None
        for i, st in enumerate(states):
            v = st["vals"]
            if v[q] == 0 and v.get("CK") == 0 and v.get("D") == 0 and v.get("RN", 1) == 1 and v.get("SN", 1) == 1:
                init = i
                break
        if init is None:
            raise EvalError(f"{cell.name}: no quiet starting state")
    for st in states:
        st["inputs"] = {k: st["vals"][k] for k in cell.inputs}
    return dict(states=states, trans=trans, init=init, n_checked=n_checked)


# ------------------------------------------------------------------ the library
def _dff_model(q, old, new):
    return new["D"] if (old["CK"] == 0 and new["CK"] == 1) else q


def _dffr_model(q, old, new):
    if new["RN"] == 0:
        return 0
    return new["D"] if (old["CK"] == 0 and new["CK"] == 1) else q


def _dffs_model(q, old, new):
    if new["SN"] == 0:
        return 1
    return new["D"] if (old["CK"] == 0 and new["CK"] == 1) else q


def _comb(name, title, inputs, out, pu, pd, fn, family, caption=None):
    return Cell(name, title, inputs, [out], [("gate", out, pu, pd, caption or name)],
                fn=lambda **k: {out: fn(**k)}, family=family)


def library():
    c = {}

    def add(cell):
        c[cell.name] = cell

    add(_comb("INV", "Inverter", ["A"], "ZN", "A", "A", lambda A: not A, "inv"))
    add(_comb("NAND2", "2-input NAND", ["A1", "A2"], "ZN", P("A1", "A2"), S("A1", "A2"),
              lambda A1, A2: not (A1 and A2), "nand"))
    add(_comb("NAND3", "3-input NAND", ["A1", "A2", "A3"], "ZN", P("A1", "A2", "A3"), S("A1", "A2", "A3"),
              lambda A1, A2, A3: not (A1 and A2 and A3), "nand"))
    add(_comb("NAND4", "4-input NAND", ["A1", "A2", "A3", "A4"], "ZN", P("A1", "A2", "A3", "A4"),
              S("A1", "A2", "A3", "A4"), lambda A1, A2, A3, A4: not (A1 and A2 and A3 and A4), "nand"))
    add(_comb("NOR2", "2-input NOR", ["A1", "A2"], "ZN", S("A1", "A2"), P("A1", "A2"),
              lambda A1, A2: not (A1 or A2), "nor"))
    add(_comb("NOR3", "3-input NOR", ["A1", "A2", "A3"], "ZN", S("A1", "A2", "A3"), P("A1", "A2", "A3"),
              lambda A1, A2, A3: not (A1 or A2 or A3), "nor"))
    add(_comb("NOR4", "4-input NOR", ["A1", "A2", "A3", "A4"], "ZN", S("A1", "A2", "A3", "A4"),
              P("A1", "A2", "A3", "A4"), lambda A1, A2, A3, A4: not (A1 or A2 or A3 or A4), "nor"))
    # AND-OR-INVERT: ZN = !(A + B1.B2)
    add(_comb("AOI21", "AND-OR-INVERT (2-1)", ["A", "B1", "B2"], "ZN",
              S(P("B1", "B2"), "A"), P(S("B1", "B2"), "A"),
              lambda A, B1, B2: not (A or (B1 and B2)), "aoi"))
    add(_comb("AOI22", "AND-OR-INVERT (2-2)", ["A1", "A2", "B1", "B2"], "ZN",
              S(P("A1", "A2"), P("B1", "B2")), P(S("A1", "A2"), S("B1", "B2")),
              lambda A1, A2, B1, B2: not ((A1 and A2) or (B1 and B2)), "aoi"))
    add(_comb("AOI211", "AND-OR-INVERT (2-1-1)", ["A", "B", "C1", "C2"], "ZN",
              S(P("C1", "C2"), "A", "B"), P(S("C1", "C2"), "A", "B"),
              lambda A, B, C1, C2: not ((C1 and C2) or A or B), "aoi"))
    add(_comb("AOI221", "AND-OR-INVERT (2-2-1)", ["A", "B1", "B2", "C1", "C2"], "ZN",
              S(P("B1", "B2"), P("C1", "C2"), "A"), P(S("B1", "B2"), S("C1", "C2"), "A"),
              lambda A, B1, B2, C1, C2: not ((B1 and B2) or (C1 and C2) or A), "aoi"))
    # OR-AND-INVERT: ZN = !(A . (B1 + B2))
    add(_comb("OAI21", "OR-AND-INVERT (2-1)", ["A", "B1", "B2"], "ZN",
              P(S("B1", "B2"), "A"), S(P("B1", "B2"), "A"),
              lambda A, B1, B2: not (A and (B1 or B2)), "oai"))
    add(_comb("OAI22", "OR-AND-INVERT (2-2)", ["A1", "A2", "B1", "B2"], "ZN",
              P(S("A1", "A2"), S("B1", "B2")), S(P("A1", "A2"), P("B1", "B2")),
              lambda A1, A2, B1, B2: not ((A1 or A2) and (B1 or B2)), "oai"))
    add(_comb("OAI211", "OR-AND-INVERT (2-1-1)", ["A", "B", "C1", "C2"], "ZN",
              P(S("C1", "C2"), "A", "B"), S(P("C1", "C2"), "A", "B"),
              lambda A, B, C1, C2: not ((C1 or C2) and A and B), "oai"))
    add(_comb("OAI221", "OR-AND-INVERT (2-2-1)", ["A", "B1", "B2", "C1", "C2"], "ZN",
              P(S("B1", "B2"), S("C1", "C2"), "A"), S(P("B1", "B2"), P("C1", "C2"), "A"),
              lambda A, B1, B2, C1, C2: not ((B1 or B2) and (C1 or C2) and A), "oai"))

    # two stages: a gate, then an inverter
    add(Cell("BUF", "Buffer", ["A"], ["Z"],
             [("gate", "ZN", "A", "A", "inverter"), ("gate", "Z", "ZN", "ZN", "inverter")],
             fn=lambda A: {"Z": A}, family="twostage"))
    add(Cell("AND2", "2-input AND", ["A1", "A2"], ["ZN"],
             [("gate", "nd", P("A1", "A2"), S("A1", "A2"), "NAND2"), ("gate", "ZN", "nd", "nd", "inverter")],
             fn=lambda A1, A2: {"ZN": A1 and A2}, family="twostage"))
    add(Cell("OR2", "2-input OR", ["A1", "A2"], ["ZN"],
             [("gate", "nr", S("A1", "A2"), P("A1", "A2"), "NOR2"), ("gate", "ZN", "nr", "nr", "inverter")],
             fn=lambda A1, A2: {"ZN": A1 or A2}, family="twostage"))

    add(Cell("CLKBUF", "Clock buffer", ["A"], ["Z"],
             [("gate", "ZN", "A", "A", "inverter"), ("gate", "Z", "ZN", "ZN", "inverter")],
             fn=lambda A: {"Z": A}, family="twostage"))
    add(Cell("AND3", "3-input AND", ["A1", "A2", "A3"], ["ZN"],
             [("gate", "nd", P("A1", "A2", "A3"), S("A1", "A2", "A3"), "NAND3"), ("gate", "ZN", "nd", "nd", "inverter")],
             fn=lambda A1, A2, A3: {"ZN": A1 and A2 and A3}, family="twostage"))
    add(Cell("AND4", "4-input AND", ["A1", "A2", "A3", "A4"], ["ZN"],
             [("gate", "nd", P("A1", "A2", "A3", "A4"), S("A1", "A2", "A3", "A4"), "NAND4"), ("gate", "ZN", "nd", "nd", "inverter")],
             fn=lambda A1, A2, A3, A4: {"ZN": A1 and A2 and A3 and A4}, family="twostage"))
    add(Cell("OR3", "3-input OR", ["A1", "A2", "A3"], ["ZN"],
             [("gate", "nr", S("A1", "A2", "A3"), P("A1", "A2", "A3"), "NOR3"), ("gate", "ZN", "nr", "nr", "inverter")],
             fn=lambda A1, A2, A3: {"ZN": A1 or A2 or A3}, family="twostage"))
    add(Cell("OR4", "4-input OR", ["A1", "A2", "A3", "A4"], ["ZN"],
             [("gate", "nr", S("A1", "A2", "A3", "A4"), P("A1", "A2", "A3", "A4"), "NOR4"), ("gate", "ZN", "nr", "nr", "inverter")],
             fn=lambda A1, A2, A3, A4: {"ZN": A1 or A2 or A3 or A4}, family="twostage"))
    add(_comb("OAI222", "OR-AND-INVERT (2-2-2)", ["A1", "A2", "B1", "B2", "C1", "C2"], "ZN",
              P(S("A1", "A2"), S("B1", "B2"), S("C1", "C2")), S(P("A1", "A2"), P("B1", "B2"), P("C1", "C2")),
              lambda A1, A2, B1, B2, C1, C2: not ((A1 or A2) and (B1 or B2) and (C1 or C2)), "oai"))

    # XNOR = !((A + B) . !(A.B)): a NAND, then an OR-AND-INVERT that reuses A and B
    add(Cell("XNOR2", "2-input XNOR (equality)", ["A", "B"], ["ZN"],
             [("gate", "nd", P("A", "B"), S("A", "B"), "NAND2: nd = !(A.B)"),
              ("gate", "ZN", P(S("A", "B"), "nd"), S(P("A", "B"), "nd"), "OAI21: ZN = !((A+B).nd)")],
             fn=lambda A, B: {"ZN": A == B}, family="xor"))
    # XOR = !(A.B + !(A + B)): a NOR, then an AND-OR-INVERT
    add(Cell("XOR2", "2-input XOR (difference)", ["A", "B"], ["Z"],
             [("gate", "nr", S("A", "B"), P("A", "B"), "NOR2: nr = !(A+B)"),
              ("gate", "Z", S(P("A", "B"), "nr"), P(S("A", "B"), "nr"), "AOI21: Z = !(A.B + nr)")],
             fn=lambda A, B: {"Z": A != B}, family="xor"))
    # Z = S ? B : A, as an inverter for S, an AND-OR-INVERT (2-2), and an output inverter
    add(Cell("MUX2", "2-to-1 multiplexer", ["A", "B", "S"], ["Z"],
             [("gate", "SN", "S", "S", "inverter: SN = !S"),
              ("gate", "ZN", S(P("A", "SN"), P("B", "S")), P(S("A", "SN"), S("B", "S")), "AOI22: ZN = !(A.SN + B.S)"),
              ("gate", "Z", "ZN", "ZN", "inverter")],
             fn=lambda A, B, S: {"Z": B if S else A}, family="mux"))
    # half adder: S = A xor B (as above), CO = A.B from the NAND that the XOR path does not have, so
    # this one uses NAND + inverter for the carry and NOR + AOI21 for the sum
    add(Cell("HA", "Half adder", ["A", "B"], ["CO", "S"],
             [("gate", "nd", P("A", "B"), S("A", "B"), "NAND2: nd = !(A.B)"),
              ("gate", "CO", "nd", "nd", "inverter: CO = A.B"),
              ("gate", "nr", S("A", "B"), P("A", "B"), "NOR2: nr = !(A+B)"),
              ("gate", "S", S("CO", "nr"), P("CO", "nr"), "NOR2: S = !(CO + nr)")],
             fn=lambda A, B: {"CO": A and B, "S": A != B}, family="adder"))
    # mirror adder. The carry gate's pull-up is the SAME shape as its pull-down (not the dual):
    # carry is a majority function, and majority is its own dual. The sum gate reuses !CO.
    carry = P(S("A", "B"), S("CI", P("A", "B")))
    carry_up = P(S("A", "B"), S(P("A", "B"), "CI"))
    summ = P(S("A", "B", "CI"), S("CON", P("A", "B", "CI")))
    summ_up = P(S("A", "B", "CI"), S(P("A", "B", "CI"), "CON"))
    add(Cell("FA", "Full adder (mirror adder)", ["A", "B", "CI"], ["CO", "S"],
             [("gate", "CON", carry_up, carry, "carry gate: CON = !majority(A,B,CI)"),
              ("gate", "SN", summ_up, summ, "sum gate: SN = !(A.B.CI + CON.(A+B+CI))"),
              ("gate", "CO", "CON", "CON", "inverter"),
              ("gate", "S", "SN", "SN", "inverter")],
             fn=lambda A, B, CI: {"CO": (A + B + CI) >= 2, "S": (A + B + CI) % 2}, family="adder"))

    # D flip-flop: two latches made of transmission gates. Master is open while CK = 0, slave while CK = 1.
    add(Cell("DFF", "D flip-flop (rising edge)", ["D", "CK"], ["Q", "QN"],
             [("gate", "CKN", "CK", "CK", "clock inverter: CKN = !CK"),
              ("tg", "D", "m", "CKN", "CK", "master gate: open while CK = 0"),
              ("gate", "mb", "m", "m", "master inverter"),
              ("gate", "m", S("mb", "CKN"), S("CK", "mb"), "master keeper: drives m while CK = 1"),
              ("tg", "mb", "s", "CK", "CKN", "slave gate: open while CK = 1"),
              ("gate", "Q", "s", "s", "slave inverter: Q = !s"),
              ("gate", "s", S("Q", "CK"), S("CKN", "Q"), "slave keeper: drives s while CK = 0"),
              ("gate", "QN", "Q", "Q", "output inverter: QN = !Q")],
             seq=_dff_model, family="flop", place=[[0], [1, 2, 3], [4, 5, 6], [7]]))
    # the same with an asynchronous active-low reset RN: the master inverter and the slave keeper
    # become NANDs with RN, so RN = 0 forces mb = 1 and s = 1, that is Q = 0, whatever the clock does
    add(Cell("DFFR", "D flip-flop with reset", ["D", "CK", "RN"], ["Q", "QN"],
             [("gate", "CKN", "CK", "CK", "clock inverter: CKN = !CK"),
              ("tg", "D", "m", "CKN", "CK", "master gate: open while CK = 0"),
              ("gate", "mb", P("m", "RN"), S("m", "RN"), "master NAND: mb = !(m.RN)"),
              ("gate", "m", S("mb", "CKN"), S("CK", "mb"), "master keeper: drives m while CK = 1"),
              ("tg", "mb", "s", "CK", "CKN", "slave gate: open while CK = 1"),
              ("gate", "Q", "s", "s", "slave inverter: Q = !s"),
              ("gate", "s", S(P("Q", "RN"), "CK"), S("CKN", "Q", "RN"), "slave keeper NAND: s = !(Q.RN) while CK = 0"),
              ("gate", "QN", "Q", "Q", "output inverter: QN = !Q")],
             seq=_dffr_model, family="flop", place=[[0], [1, 2, 3], [4, 5, 6], [7]]))
    # asynchronous active-low set SN: the master keeper and the slave inverter become NANDs with SN,
    # so SN = 0 forces m = 1 (while the master is closed) and Q = 1, whatever the clock does
    add(Cell("DFFS", "D flip-flop with set", ["D", "CK", "SN"], ["Q", "QN"],
             [("gate", "CKN", "CK", "CK", "clock inverter: CKN = !CK"),
              ("tg", "D", "m", "CKN", "CK", "master gate: open while CK = 0"),
              ("gate", "mb", "m", "m", "master inverter"),
              ("gate", "m", S(P("mb", "SN"), "CKN"), S("CK", "mb", "SN"), "master keeper NAND: m = !(mb.SN) while CK = 1"),
              ("tg", "mb", "s", "CK", "CKN", "slave gate: open while CK = 1"),
              ("gate", "Q", P("s", "SN"), S("s", "SN"), "slave NAND: Q = !(s.SN)"),
              ("gate", "s", S("Q", "CK"), S("CKN", "Q"), "slave keeper: drives s while CK = 0"),
              ("gate", "QN", "Q", "Q", "output inverter: QN = !Q")],
             seq=_dffs_model, family="flop", place=[[0], [1, 2, 3], [4, 5, 6], [7]]))
    return c


def liberty_fn(expr):
    """Turn a Liberty function string such as '!(A | (B1 & B2))' into a Python function of the pins."""
    py = expr.replace("!", " not ").replace("&", " and ").replace("|", " or ").replace("^", " != ")
    code = compile(py.strip(), "<liberty>", "eval")
    return lambda **pins: bool(eval(code, {"__builtins__": {}}, {k: bool(v) for k, v in pins.items()}))


def check_against_liberty(cell, lib_cells):
    """If the open Liberty file's facts are available, compare our reference function with the
    library's own function string for the same cell. Returns the number of outputs compared."""
    entry = lib_cells.get(cell.liberty)
    if not entry or cell.fn is None:
        return 0
    n = 0
    for out in cell.outputs:
        fn = entry.get("pins", {}).get(out, {}).get("fn")
        if not fn:
            continue
        f = liberty_fn(fn)
        for bits in itertools.product((0, 1), repeat=len(cell.inputs)):
            ins = dict(zip(cell.inputs, bits))
            if bool(cell.fn(**ins)[out]) != f(**ins):
                raise EvalError(f"{cell.name}: differs from the library function {fn} at {ins}")
        n += 1
    return n


if __name__ == "__main__":
    for name, cell in library().items():
        r = check_cell(cell)
        print(f"{name:7s} {len(cell.trans):2d} transistors  {len(r['states']):3d} states  {r['n_checked']:4d} cases ok")
