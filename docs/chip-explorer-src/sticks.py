"""Stick diagrams, generated from a cell's transistor netlist (cells.py) and checked against it.

Conventions are the ones in EE271 Lecture 4, "Layout and Fabrication", slides 25 to 32
("Stick Diagrams", "An Example - Step 1 ... Step 5", "What does this layout implement?"):

  * power rails are horizontal lines in the top metal layer (magenta), Vdd at the top, GND at the bottom
  * PMOS share one horizontal p-diffusion line (orange) near Vdd; NMOS share one n-diffusion line (green) near GND
  * polysilicon gates are vertical red lines; where red crosses orange or green there is a transistor
  * signal wires are blue metal; a connection between layers is a black dot (contact)
  * inputs are labelled at the ends of the poly lines

What this file does, in the lecture's order:
  step 3  find an order of the gates in which neighbouring transistors share a source/drain in BOTH
          rows (an Euler path through each network), by exhaustive search per stage
  step 4  that order is common to both rows, so each gate is one straight poly line
  step 5  connect: rails, and every net that touches more than one piece of diffusion, on one
          metal layer with no two wires of the same layer crossing

Then `extract` reads the finished drawing back like a layout-versus-schematic check: it finds the
transistors (poly crossing diffusion) and what is connected to what (touching sticks of one layer,
contacts between layers), and `check` compares that with the netlist. build.py stops on a mismatch.

One shortcut, the same one textbook figures of larger cells take: a signal that feeds several
poly lines (an input used twice, or the output of one stage driving a gate of the next) is shown
by giving those poly lines the same label, not by drawing the wire between them.
"""
import itertools

from cells import VDD, GND

PITCH = 40          # distance between neighbouring gates
TRACK = 16          # distance between wiring tracks in the channel


class StickError(Exception):
    pass


# ------------------------------------------------------------------ step 3: order the gates
def _stage_pairings(cell, k):
    """All ways to put the stage's PMOS and NMOS into columns. A PMOS and an NMOS with the same
    gate signal share a column (one poly line). What is left over (clocked transistors in a
    flip-flop) is paired into columns whose two halves are separate poly stubs."""
    ps = [t for t in cell.trans if t.stage == k and t.kind == "p"]
    ns = [t for t in cell.trans if t.stage == k and t.kind == "n"]
    gates = []
    for t in ps + ns:
        if t.gate not in gates:
            gates.append(t.gate)
    per_gate = []
    for g in gates:
        pg, ng = [t for t in ps if t.gate == g], [t for t in ns if t.gate == g]
        m = min(len(pg), len(ng))
        opts = set()
        for psel in itertools.combinations(pg, m):
            for nsel in itertools.permutations(ng, m):
                pairs = tuple(sorted(zip(psel, nsel), key=lambda pn: pn[0].name))
                rest_p = tuple(t for t in pg if t not in psel)
                rest_n = tuple(t for t in ng if t not in nsel)
                opts.add((pairs, rest_p, rest_n))
        per_gate.append(sorted(opts, key=lambda o: [(p.name, n.name) for p, n in o[0]]))
    out = []
    for combo in itertools.product(*per_gate):
        cols = [pn for c in combo for pn in c[0]]
        left_p = [t for c in combo for t in c[1]]
        left_n = [t for c in combo for t in c[2]]
        m = min(len(left_p), len(left_n))
        for nsel in itertools.permutations(left_n, m):
            extra = list(zip(left_p[:m], nsel)) + [(t, None) for t in left_p[m:]] + \
                    [(None, t) for t in left_n if t not in nsel]
            out.append(cols + extra)
    return out


def _orient_all(row, cap=16):
    """row: transistors left to right. Choose which end of each one points left so that as many
    neighbours as possible share a net. Returns (breaks, list of options); each option is
    [(left net, right net), ...]. Several options exist when a transistor can be flipped in place
    (a single transistor between two breaks, or transistors in parallel)."""
    if not row:
        return 0, [[]]
    ends = [((t.a, t.b), (t.b, t.a)) for t in row]
    n = len(row)
    # tail[i][o] = fewest breaks from transistor i to the end, given i has orientation o
    tail = [[0, 0] for _ in range(n)]
    for i in range(n - 2, -1, -1):
        for o in (0, 1):
            tail[i][o] = min(tail[i + 1][q] + (0 if ends[i][o][1] == ends[i + 1][q][0] else 1) for q in (0, 1))
    best = min(tail[0])
    out = []

    def walk(i, o, acc):
        if len(out) >= cap:
            return
        acc = acc + [ends[i][o]]
        if i == n - 1:
            out.append(acc)
            return
        for q in (0, 1):
            if tail[i + 1][q] + (0 if ends[i][o][1] == ends[i + 1][q][0] else 1) == tail[i][o]:
                walk(i + 1, q, acc)

    for o in (0, 1):
        if tail[0][o] == best:
            walk(0, o, [])
    uniq = []
    for opt in out:
        if opt not in uniq:
            uniq.append(opt)
    return best, uniq


def _orient(row):
    breaks, opts = _orient_all(row)
    return breaks, opts[0]


class Plan:
    """A complete placement: columns (with spacers), the nodes of both diffusion rows, the wires."""


def make_plan(cell, columns):
    """The best placement for this order of columns, over the ways each row can be oriented."""
    opts = {}
    for kind, idx in (("p", 0), ("n", 1)):
        opts[kind] = _orient_all([col[idx] for col in columns if col[idx] is not None])[1]
    best, err = None, None
    for pe in opts["p"]:
        for ne in opts["n"]:
            try:
                plan = _make_plan(cell, columns, {"p": pe, "n": ne})
            except StickError as e:
                err = e
                continue
            if best is None or _score(plan) < _score(best):
                best = plan
    if best is None:
        raise err
    return best


def _make_plan(cell, columns, orient):
    """columns: list of (pmos or None, nmos or None), left to right. Returns a Plan or raises
    StickError when the wiring cannot be done on one metal layer without a crossing."""
    plan = Plan()
    rows = {}
    for kind, idx in (("p", 0), ("n", 1)):
        row = [(c, col[idx]) for c, col in enumerate(columns) if col[idx] is not None]
        rows[kind] = (row, orient[kind])
    # a spacer wherever a row has to break between two gates that sit next to each other
    spacer_after = set()
    for kind in "pn":
        row, ends = rows[kind]
        for i in range(len(row) - 1):
            if ends[i][1] != ends[i + 1][0] and row[i + 1][0] == row[i][0] + 1:
                spacer_after.add(row[i][0])
    new_index, cols, k = {}, [], 0
    for c, col in enumerate(columns):
        new_index[c] = k
        cols.append(col)
        k += 1
        if c in spacer_after:
            cols.append((None, None))
            k += 1
    plan.columns = cols
    plan.n_spacers = len(spacer_after)
    plan.col_of = {}
    # nodes: the pieces of diffusion between gates. slot s is the gap just left of column s.
    plan.nodes = {"p": [], "n": []}       # dict(net, slot, strip)
    plan.strips = {"p": [], "n": []}      # (first slot, last slot)
    plan.tx = []                          # dict(t, kind, col, left, right)
    plan.breaks = {"p": 0, "n": 0}
    for kind in "pn":
        row, ends = rows[kind]
        if not row:
            continue
        strip, first = 0, None
        for i, (c, t) in enumerate(row):
            col = new_index[c]
            plan.col_of[t.name] = col
            plan.tx.append(dict(t=t, kind=kind, col=col, left=ends[i][0], right=ends[i][1]))
            if i == 0:
                plan.nodes[kind].append(dict(net=ends[i][0], slot=col, strip=strip))
                first = col
            if i == len(row) - 1:
                plan.nodes[kind].append(dict(net=ends[i][1], slot=col + 1, strip=strip))
                plan.strips[kind].append((first, col + 1))
            elif ends[i][1] == ends[i + 1][0]:
                plan.nodes[kind].append(dict(net=ends[i][1], slot=col + 1, strip=strip))
            else:
                nxt = new_index[row[i + 1][0]]
                plan.nodes[kind].append(dict(net=ends[i][1], slot=col + 1, strip=strip))
                plan.strips[kind].append((first, col + 1))
                strip += 1
                plan.breaks[kind] += 1
                plan.nodes[kind].append(dict(net=ends[i + 1][0], slot=nxt, strip=strip))
                first = nxt
                if nxt < col + 2:
                    raise StickError("internal: break without room")
    # ---- step 5: which nets need a wire
    for n in plan.nodes["p"]:
        if n["net"] == GND:
            raise StickError("GND in the p row")
    for n in plan.nodes["n"]:
        if n["net"] == VDD:
            raise StickError("Vdd in the n row")
    pins = {}
    for kind in "pn":
        for n in plan.nodes[kind]:
            if n["net"] not in (VDD, GND):
                pins.setdefault(n["net"], {"p": [], "n": []})[kind].append(n["slot"])
    gate_nets = {t.gate for t in cell.trans}
    wired, plan.pins_only, plan.unlabelled = {}, {}, {}
    for net, pn in pins.items():
        if len(pn["p"]) + len(pn["n"]) >= 2:
            wired[net] = pn
        elif net in gate_nets or net in cell.outputs or net in cell.inputs:
            plan.pins_only[net] = pn
        else:
            plan.unlabelled[net] = pn        # a series node inside a stack: shared diffusion, no contact
    _route(plan, wired)
    return plan


def _levels(wires):
    """Order wires that share one routing region so that no two cross. Each wire is a horizontal
    run from slot lo to slot hi with stubs at `top` (coming from the row above the region) and
    `bot` (from the row below). A stub may not cross another net's run, so: a sits above b
    whenever a has a top stub inside b's span, and below b whenever it has a bottom stub there.
    Returns the number of levels (level 0 is nearest the upper row) or None if they must cross."""
    n = len(wires)
    above = [set() for _ in range(n)]
    for i, a in enumerate(wires):
        for j, b in enumerate(wires):
            if i == j or a["net"] == b["net"]:
                continue
            if any(b["lo"] <= x <= b["hi"] for x in a["top"]):
                above[i].add(j)
            if any(b["lo"] <= x <= b["hi"] for x in a["bot"]):
                above[j].add(i)
    preds = [{i for i in range(n) if j in above[i]} for j in range(n)]

    def clash(i, lv, skip=None):
        w = wires[i]
        return any(o != i and o != skip and wires[o].get("level") == lv and
                   not (wires[o]["hi"] < w["lo"] or w["hi"] < wires[o]["lo"]) for o in range(n))

    done, remaining = [], list(range(n))
    for w in wires:
        w["level"] = None
    while remaining:
        ready = [i for i in remaining if preds[i] <= set(done)]
        if not ready:
            return None
        for i in ready:
            lv = max([wires[q]["level"] + 1 for q in preds[i]] or [0])
            while clash(i, lv):
                lv += 1
            wires[i]["level"] = lv
            done.append(i)
            remaining.remove(i)
    n_levels = max([w["level"] for w in wires] or [-1]) + 1
    # a wire with no stub from the upper row sits as low as it can, next to the lower row
    for i in reversed(done):
        if wires[i]["top"]:
            continue
        lv = min([wires[q]["level"] - 1 for q in above[i]] or [n_levels - 1])
        while lv > wires[i]["level"] and clash(i, lv):
            lv -= 1
        wires[i]["level"] = max(wires[i]["level"], lv)
    return n_levels


def _route(plan, wired):
    """Connect every net in `wired` on one metal layer without crossings.

    A net is wired pin to pin: neighbouring p-row pins, neighbouring n-row pins, and one link
    between the rows. A link between the rows runs in the channel between them (region M). A link
    along one row may run in the channel too, or on the far side of its row: between the p row
    and the Vdd rail (region U) or between the n row and the GND rail (region L). The far side is
    only open where no power contact has to pass, since those are on the same metal layer.
    Tries all-in-the-channel first, then moves as few links out as possible."""
    links = []
    for net, pn in wired.items():
        t, b = sorted(pn["p"]), sorted(pn["n"])
        for x, y in zip(t, t[1:]):
            links.append(dict(net=net, ends=(("p", x), ("p", y)), flex="U"))
        for x, y in zip(b, b[1:]):
            links.append(dict(net=net, ends=(("n", x), ("n", y)), flex="L"))
        if t and b:
            x, y = min(((x, y) for x in t for y in b), key=lambda xy: (abs(xy[0] - xy[1]), xy))
            links.append(dict(net=net, ends=(("p", x), ("n", y)), flex=None))
    flex = [i for i, l in enumerate(links) if l["flex"]]
    power = {"U": [n["slot"] for n in plan.nodes["p"] if n["net"] == VDD],
             "L": [n["slot"] for n in plan.nodes["n"] if n["net"] == GND]}

    def attempt(moved):
        regions = {"M": [], "U": [], "L": []}
        for i, l in enumerate(links):
            regions[l["flex"] if i in moved else "M"].append(l)
        out, counts = [], {}
        for reg, ls in regions.items():
            # links of one net that share a pin become one wire
            wires = []
            for l in ls:
                pinset = set(l["ends"])
                merged = [w for w in wires if w["net"] == l["net"] and w["pins"] & pinset]
                for w in merged:
                    pinset |= w["pins"]
                    wires.remove(w)
                wires.append(dict(net=l["net"], pins=pinset))
            for w in wires:
                slots = [x for _, x in w["pins"]]
                w["lo"], w["hi"], w["region"] = min(slots), max(slots), reg
                if reg == "M":
                    w["top"] = sorted(x for k, x in w["pins"] if k == "p")
                    w["bot"] = sorted(x for k, x in w["pins"] if k == "n")
                else:
                    # seen from its own row, every stub comes from that row
                    w["top"], w["bot"] = sorted(slots), []
                    if any(w["lo"] <= x <= w["hi"] for x in power[reg]):
                        return None
            n = _levels(wires)
            if n is None:
                return None
            counts[reg] = n
            out += wires
        return out, counts

    tries = 0
    for k in range(len(flex) + 1):
        best = None
        for moved in itertools.combinations(flex, k):
            tries += 1
            if tries > 400:
                break
            res = attempt(set(moved))
            if res is None:
                continue
            wires, counts = res
            key = (sum(counts.values()), sum(w["hi"] - w["lo"] for w in wires))
            if best is None or key < best[0]:
                best = (key, wires, counts)
        if best:
            plan.wires, plan.levels = best[1], best[2]
            plan.n_levels = sum(best[2].values())
            plan.n_moved = k
            plan.length = best[0][1]
            return
        if tries > 400:
            break
    raise StickError("wires would have to cross: " + ", ".join(sorted(wired)))


def _row_breaks(cols, idx):
    return _orient([c[idx] for c in cols if c[idx] is not None])[0]


def _group_pairings(cell, stages):
    out = [[]]
    for k in stages:
        out = [a + b for a in out for b in _stage_pairings(cell, k)]
    return out


def _stage_candidates(cell, stages, keep=120):
    """Every order of the stage's columns, best first: fewest diffusion breaks, then the order the
    inputs are declared in (so A1 comes before A2 when nothing else decides)."""
    rank = {g: i for i, g in enumerate(cell.inputs)}
    seen, cands = set(), []
    for pairing in _group_pairings(cell, stages):
        for perm in itertools.permutations(pairing):
            sig = tuple((p.name if p else "", n.name if n else "") for p, n in perm)
            lab = tuple((p.gate if p else "", n.gate if n else "") for p, n in perm)
            if sig in seen:
                continue
            seen.add(sig)
            breaks = _row_breaks(perm, 0) + _row_breaks(perm, 1)
            natural = [rank.get((p or n).gate, 99) for p, n in perm]
            cands.append((breaks, natural, lab, sig, list(perm)))
    cands.sort(key=lambda c: c[:4])
    best = cands[0][0]
    out, labs = [], set()
    for c in cands:
        if c[0] > best + 1 or len(out) >= keep:
            break
        out.append(c[4])
    return out


def _score(plan):
    return (plan.n_spacers, plan.n_moved, plan.n_levels, plan.length)


def best_plan(cell, beam=24):
    """Search the gate orders stage by stage and keep the placement with the fewest diffusion
    breaks that can be wired on one metal layer, then the fewest tracks, then the shortest wires."""
    partial = [[]]
    for k, stages in enumerate(cell.place):
        cands = _stage_candidates(cell, stages)
        scored = []
        for base in partial:
            for cand in cands:
                cols = base + cand
                try:
                    plan = make_plan(cell, cols)
                except StickError:
                    continue
                scored.append((_score(plan), len(scored), cols))
        if not scored:
            raise StickError(f"{cell.name}: no order of the gates can be wired on one metal layer (block {k + 1})")
        scored.sort(key=lambda s: s[:2])
        partial = [s[2] for s in scored[:beam]]
    return make_plan(cell, partial[0])


# ------------------------------------------------------------------ the drawing, as plain geometry
def geometry(cell, plan, tile=None):
    """Sticks, contacts and labels with coordinates. Returns a dict; nothing here knows about SVG."""
    K = len(plan.columns)
    stub_top = any(p is not None and (n is None or n.gate != p.gate) for p, n in plan.columns)
    top = 30 if stub_top else 14
    X0 = 38
    nU, nM, nL = plan.levels.get("U", 0), max(plan.levels.get("M", 0), 1), plan.levels.get("L", 0)
    if tile:
        # a tile of the whole-chip map: every cell gets the same height and no margins, so that
        # neighbours in a row line up and their power rails join
        top, X0 = 30, 4
        nU, nM, nL = max(nU, tile["U"]), max(nM, tile["M"]), max(nL, tile["L"])
    vdd_y = top
    p_y = vdd_y + max(34, 34 + TRACK * nU)
    track0 = p_y + 24
    n_y = track0 + TRACK * (nM - 1) + 24
    gnd_y = n_y + max(34, 34 + TRACK * nL)

    def track_y(w):
        if w["region"] == "M":
            return track0 + TRACK * w["level"]
        if w["region"] == "U":
            return p_y - 20 - TRACK * w["level"]
        return n_y + 20 + TRACK * w["level"]

    def xs(s):
        return X0 + 8 + PITCH * s

    def xc(c):
        return xs(c) + PITCH / 2.0

    g = dict(width=xs(K) + (12 if tile else 8 + 34), height=gnd_y + 30, segs=[], contacts=[], labels=[], tx=[], names=[])
    seg = lambda layer, x1, y1, x2, y2, **kw: g["segs"].append(dict(layer=layer, x1=x1, y1=y1, x2=x2, y2=y2, **kw))
    # step 1: rails
    seg("rail", 0 if tile else X0 - 6, vdd_y, g["width"] if tile else xs(K) + 14, vdd_y, step=1, name=VDD)
    seg("rail", 0 if tile else X0 - 6, gnd_y, g["width"] if tile else xs(K) + 14, gnd_y, step=1, name=GND)
    if not tile:
        g["labels"].append(dict(x=X0 - 10, y=vdd_y + 4, text="Vdd", anchor="end", step=1, cls="rail"))
        g["labels"].append(dict(x=X0 - 10, y=gnd_y + 4, text="GND", anchor="end", step=1, cls="rail"))
    g["names"].append(dict(layer="rail", x=X0, y=vdd_y, name=VDD))
    g["names"].append(dict(layer="rail", x=X0, y=gnd_y, name=GND))
    # step 2: diffusion
    for kind, y, layer in (("p", p_y, "pdiff"), ("n", n_y, "ndiff")):
        for a, b in plan.strips[kind]:
            seg(layer, xs(a) - 8, y, xs(b) + 8, y, step=2)
    # steps 3 and 4: poly. A shared gate is one line through both rows; until step 4 it is shown as two stubs.
    for c, (p, n) in enumerate(plan.columns):
        x = xc(c)
        if p is not None and n is not None and p.gate == n.gate:
            seg("poly", x, vdd_y - 9, x, gnd_y + 9, step=4, gate=p.gate, real=True)
            seg("poly", x, p_y - 13, x, p_y + 13, step=3, until=3, gate=p.gate, real=False)
            seg("poly", x, n_y - 13, x, n_y + 13, step=3, until=3, gate=p.gate, real=False)
            g["labels"].append(dict(x=x, y=gnd_y + 21, text=p.gate, anchor="middle", step=3, cls="gate", net=p.gate))
        else:
            if p is not None:
                seg("poly", x, vdd_y - 9, x, p_y + 13, step=3, gate=p.gate, real=True)
                g["labels"].append(dict(x=x, y=vdd_y - 13, text=p.gate, anchor="middle", step=3, cls="gate", net=p.gate))
            if n is not None:
                seg("poly", x, n_y - 13, x, gnd_y + 9, step=3, gate=n.gate, real=True)
                g["labels"].append(dict(x=x, y=gnd_y + 21, text=n.gate, anchor="middle", step=3, cls="gate", net=n.gate))
    for tx in plan.tx:
        y = p_y if tx["kind"] == "p" else n_y
        g["tx"].append(dict(name=tx["t"].name, kind=tx["kind"], gate=tx["t"].gate, x=xc(tx["col"]), y=y,
                            left=tx["left"], right=tx["right"]))
    # step 5: contacts and metal
    wired_nets = {w["net"] for w in plan.wires}
    want = []            # labels still to place: (text, class, step, candidates)
    for kind, y, rail_y in (("p", p_y, vdd_y), ("n", n_y, gnd_y)):
        for node in plan.nodes[kind]:
            x, net = xs(node["slot"]), node["net"]
            g["names"].append(dict(layer="pdiff" if kind == "p" else "ndiff", x=x, y=y, name=net))
            if net in (VDD, GND) or net in wired_nets or net in plan.pins_only:
                # steps 3 and 4 name every piece of diffusion, as the lecture's step 3 and 4 slides do;
                # from step 5 on the contacts and wires say the same thing
                g["labels"].append(dict(x=x, y=y - 7 if kind == "p" else y + 14, text=_pretty(net), anchor="middle",
                                        step=3, until=4, cls="node", net=net))
            if net in (VDD, GND):
                seg("m1", x, y, x, rail_y, step=5, net=net)
                g["contacts"].append(dict(x=x, y=y, kind="diff"))
                g["contacts"].append(dict(x=x, y=rail_y, kind="rail"))
            elif net in wired_nets:
                g["contacts"].append(dict(x=x, y=y, kind="diff"))
            elif net in plan.pins_only:
                dy = 14 if kind == "p" else -14
                seg("m1", x, y, x, y + dy, step=5, net=net)
                g["contacts"].append(dict(x=x, y=y, kind="diff"))
                want.append((net, "out" if net in cell.outputs else "net", 5,
                             [(x, y + dy + (11 if dy > 0 else -4), "middle"), (x + 5, y + dy + 3.5, "start"), (x - 5, y + dy + 3.5, "end")]))
            else:
                near, far = (y - 7, y + 14) if kind == "p" else (y + 14, y - 7)
                want.append((net, "node", 3, [(x, near, "middle"), (x, far, "middle")]))
    # a wire's name is a tag sitting on the wire itself (it hides a short piece of its own wire only)
    by_net = {}
    for w in sorted(plan.wires, key=lambda w: (w["region"] != "M", w["lo"] - w["hi"])):
        net, ty = w["net"], track_y(w)
        cands = by_net.setdefault(net, [])
        for k, slot in sorted(w["pins"]):
            ry = p_y if k == "p" else n_y
            seg("m1", xs(slot), ry, xs(slot), ty, step=5, net=net)
        if w["hi"] > w["lo"]:
            seg("m1", xs(w["lo"]), ty, xs(w["hi"]), ty, step=5, net=net)
            mid = (xs(w["lo"]) + xs(w["hi"])) / 2.0
            steps = [xs(w["lo"]) + PITCH / 4.0 * i for i in range(1, 4 * (w["hi"] - w["lo"]))]
            for x in sorted(steps, key=lambda x: (abs(x - mid), x)):
                cands.append((x, ty + 3.5, "middle"))
        else:
            cands.append((xs(w["lo"]), ty + 3.5, "middle"))
        for k, slot in sorted(w["pins"]):
            ry = p_y if k == "p" else n_y
            if abs(ty - ry) >= 30:
                for f in (0.5, 0.4, 0.6):
                    cands.append((xs(slot), ry + (ty - ry) * f + 3.5, "middle"))
    for net, cands in by_net.items():
        want.append((net, "out" if net in cell.outputs else "net", 5, cands))

    def box(text, cls, x, y, anchor):
        w = (6.9 if cls == "out" else 6.0) * len(text) + 3
        x0 = x - w / 2.0 if anchor == "middle" else (x if anchor == "start" else x - w)
        return (x0, y - 9, x0 + w, y + 2.5)

    def clear(bx, net, poly_ok):
        if bx[0] < 1 or bx[2] > g["width"] - 1:
            return False
        for sg in g["segs"]:
            if not sg.get("real", True) or (sg["layer"] == "m1" and sg.get("net") == net):
                continue
            if sg["layer"] == "poly" and poly_ok:
                continue
            pad = 2.6
            if not (bx[2] < min(sg["x1"], sg["x2"]) - pad or max(sg["x1"], sg["x2"]) + pad < bx[0] or
                    bx[3] < min(sg["y1"], sg["y2"]) - pad or max(sg["y1"], sg["y2"]) + pad < bx[1]):
                return False
        for c in g["contacts"]:
            if not (bx[2] < c["x"] - 4.2 or c["x"] + 4.2 < bx[0] or bx[3] < c["y"] - 4.2 or c["y"] + 4.2 < bx[1]):
                return False
        for l in g["labels"]:
            if l.get("until"):
                continue
            o = box(l["text"], l["cls"], l["x"], l["y"], l["anchor"])
            if not (bx[2] < o[0] - 1 or o[2] + 1 < bx[0] or bx[3] < o[1] or o[3] < bx[1]):
                return False
        return True

    g["crowded"] = []
    for text, cls, step, cands in want:
        pick = next((c for c in cands if clear(box(text, cls, *c), text, False)), None) or \
            next((c for c in cands if clear(box(text, cls, *c), text, True)), None)
        if pick is None:
            pick = cands[0]
            g["crowded"].append(text)
        bx = box(text, cls, *pick)
        g["labels"].append(dict(x=pick[0], y=pick[1], text=text, anchor=pick[2], step=step, cls=cls, net=text,
                                tag=None if cls == "node" else [bx[0], bx[1], bx[2] - bx[0], bx[3] - bx[1]]))
    g["rows"] = dict(p=p_y, n=n_y, vdd=vdd_y, gnd=gnd_y)
    return g


# ------------------------------------------------------------------ reading the drawing back
def _on(seg, x, y, eps=0.01):
    return (min(seg["x1"], seg["x2"]) - eps <= x <= max(seg["x1"], seg["x2"]) + eps and
            min(seg["y1"], seg["y2"]) - eps <= y <= max(seg["y1"], seg["y2"]) + eps)


def _touch(a, b):
    """Two axis-parallel sticks share at least one point."""
    return not (max(a["x1"], a["x2"]) < min(b["x1"], b["x2"]) or max(b["x1"], b["x2"]) < min(a["x1"], a["x2"]) or
                max(a["y1"], a["y2"]) < min(b["y1"], b["y2"]) or max(b["y1"], b["y2"]) < min(a["y1"], a["y2"]))


def extract(g):
    """Layout-versus-schematic, part 1: derive the transistor netlist from the geometry alone.
    Uses only: where sticks are, which layer they are on, the contacts, the gate labels on poly
    and the net names attached to rails and diffusion nodes. Returns a sorted netlist in the same
    form as Cell.netlist(). Raises StickError on a short, an open or overlapping sticks."""
    real = [s for s in g["segs"] if s.get("real", True) and s.get("until") is None]
    polys = [s for s in real if s["layer"] == "poly"]
    for a, b in itertools.combinations(polys, 2):
        if _touch(a, b):
            raise StickError("two poly sticks touch")
    items = []           # electrical pieces: ("diff", layer, x1, x2, y) / ("m1", seg) / ("rail", seg)
    tx = []
    for s in real:
        if s["layer"] in ("pdiff", "ndiff"):
            y = s["y1"]
            cuts = sorted((p for p in polys if s["x1"] < p["x1"] < s["x2"] and min(p["y1"], p["y2"]) <= y <= max(p["y1"], p["y2"])),
                          key=lambda p: p["x1"])
            edges = [s["x1"]] + [p["x1"] for p in cuts] + [s["x2"]]
            first = len(items)
            for i in range(len(edges) - 1):
                items.append(dict(layer=s["layer"], x1=edges[i], x2=edges[i + 1], y1=y, y2=y))
            for i, p in enumerate(cuts):
                tx.append(("p" if s["layer"] == "pdiff" else "n", p["gate"], first + i, first + i + 1))
        elif s["layer"] in ("m1", "rail"):
            items.append(s)
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        parent[find(i)] = find(j)

    for i, j in itertools.combinations(range(len(items)), 2):
        a, b = items[i], items[j]
        if a["layer"] == b["layer"] and a["layer"] in ("m1", "rail") and _touch(a, b):
            union(i, j)
    for c in g["contacts"]:
        lower = ("pdiff", "ndiff") if c["kind"] == "diff" else ("rail",)
        hit_low = [i for i, it in enumerate(items) if it["layer"] in lower and _on(it, c["x"], c["y"])]
        hit_m1 = [i for i, it in enumerate(items) if it["layer"] == "m1" and _on(it, c["x"], c["y"])]
        if len(hit_low) != 1 or not hit_m1:
            raise StickError(f"contact at {c['x']},{c['y']} does not join two layers")
        for i in hit_m1:
            union(hit_low[0], i)
    # a poly stick that crosses diffusion where no transistor was meant shows up as an extra transistor;
    # metal passing over a contact of another net shows up as a short below
    names = {}
    for nm in g["names"]:
        hits = [i for i, it in enumerate(items) if it["layer"] == nm["layer"] and _on(it, nm["x"], nm["y"])]
        if nm["layer"] in ("pdiff", "ndiff"):
            # a node name sits on the boundary-free middle of its piece
            hits = [i for i in hits if items[i]["x1"] < nm["x"] < items[i]["x2"]]
        if len(hits) != 1:
            raise StickError(f"name {nm['name']} is not on exactly one stick")
        root = find(hits[0])
        if names.setdefault(root, nm["name"]) != nm["name"]:
            raise StickError(f"short between {names[root]} and {nm['name']}")
    where = {}
    for root, name in names.items():
        if where.setdefault(name, root) != root:
            raise StickError(f"net {name} is in two unconnected pieces")
    out = []
    for kind, gate, i, j in tx:
        a, b = names.get(find(i)), names.get(find(j))
        if a is None or b is None:
            raise StickError("a transistor terminal has no name")
        out.append((kind, gate, tuple(sorted((a, b)))))
    return sorted(out)


def check(cell, plan, g):
    """Both checks the build relies on. Returns a small dict of facts for the page."""
    # 1. shared-diffusion order: inside every strip, neighbouring transistors must meet on the same
    #    net of the netlist, and each transistor must lie between its own two nets
    for kind in "pn":
        row = sorted((t for t in plan.tx if t["kind"] == kind), key=lambda t: t["col"])
        for t in row:
            if {t["left"], t["right"]} != set(t["t"].nets()) and not (t["left"] == t["right"] == t["t"].a == t["t"].b):
                raise StickError(f"{cell.name}: {t['t'].name} is not between its own nets")
        strip_of = {}
        for node in plan.nodes[kind]:
            strip_of.setdefault(node["strip"], []).append(node)
        n_tx = 0
        for strip, nodes in strip_of.items():
            for a, b in zip(nodes, nodes[1:]):
                between = [t for t in row if a["slot"] <= t["col"] < b["slot"]]
                if len(between) != 1 or between[0]["left"] != a["net"] or between[0]["right"] != b["net"]:
                    raise StickError(f"{cell.name}: {kind} row is not a shared-diffusion order")
                n_tx += 1
        if n_tx != len(row):
            raise StickError(f"{cell.name}: {kind} row lost a transistor")
    # 2. the drawing, read back, is the netlist
    got, want = extract(g), cell.netlist()
    if got != want:
        raise StickError(f"{cell.name}: the stick diagram is not the netlist\n  drawn: {got}\n  wanted: {want}")
    return dict(columns=len(plan.columns), gates=len(plan.columns) - plan.n_spacers, spacers=plan.n_spacers, breaks=dict(plan.breaks), tracks=dict(plan.levels),
                contacts=len(g["contacts"]), transistors=len(want))


def describe_rows(plan):
    """The two rows as text, e.g. 'Vdd [B1] n1 [B2] Vdd | ...' for the page's explanation."""
    out = {}
    for kind in "pn":
        row = sorted((t for t in plan.tx if t["kind"] == kind), key=lambda t: t["col"])
        parts, prev = [], None
        for t in row:
            if prev is None:
                parts.append(_pretty(t["left"]))
            elif prev != t["left"] or t["col"] != last_col + 1 and False:
                parts.append("|")
                parts.append(_pretty(t["left"]))
            parts.append("[" + t["t"].gate + "]")
            parts.append(_pretty(t["right"]))
            prev, last_col = t["right"], t["col"]
        out[kind] = parts
    return out


def _pretty(net):
    return "Vdd" if net == VDD else net


# ------------------------------------------------------------------ SVG
def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def svg(cell, g, uid):
    """Inline SVG. Elements carry data-step (first step of the lecture's five in which they appear),
    data-until (last step), data-t (transistor) and data-net, which app.js uses."""
    W, H = g["width"], g["height"]
    o = [f'<svg class="stick" viewBox="0 0 {W:g} {H:g}" width="{W:g}" height="{H:g}" role="img" '
         f'aria-label="Stick diagram of {_esc(cell.name)}: Vdd rail on top, p-diffusion row, n-diffusion row, GND rail at the bottom, '
         f'{len(g["tx"])} transistors where polysilicon crosses diffusion">']
    order = {"rail": 0, "pdiff": 1, "ndiff": 1, "poly": 2, "m1": 3}
    for s in sorted(g["segs"], key=lambda s: order[s["layer"]]):
        attrs = f' data-step="{s["step"]}"'
        if s.get("until"):
            attrs += f' data-until="{s["until"]}"'
        net = s.get("net") or s.get("gate") or s.get("name")
        if net:
            attrs += f' data-net="{_esc(net)}"'
        o.append(f'<line class="L-{s["layer"]}" x1="{s["x1"]:g}" y1="{s["y1"]:g}" x2="{s["x2"]:g}" y2="{s["y2"]:g}"{attrs}/>')
    for t in g["tx"]:
        kind = "PMOS" if t["kind"] == "p" else "NMOS"
        o.append(f'<rect class="tx" data-step="3" data-t="{t["name"]}" x="{t["x"] - 7:g}" y="{t["y"] - 10:g}" width="14" height="20" rx="3">'
                 f'<title>{t["name"]}: {kind}, gate {_esc(t["gate"])}, between {_esc(_pretty(t["left"]))} and {_esc(_pretty(t["right"]))}</title></rect>')
    for c in g["contacts"]:
        o.append(f'<circle class="ct" data-step="5" cx="{c["x"]:g}" cy="{c["y"]:g}" r="3.6"/>')
    for l in g["labels"]:
        net = f' data-net="{_esc(l["net"])}"' if l.get("net") else ""
        if l.get("tag"):
            x, y, w, h = l["tag"]
            o.append(f'<rect class="tag" data-step="{l["step"]}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="2"{net}/>')
        until = f' data-until="{l["until"]}"' if l.get("until") else ""
        o.append(f'<text class="lb lb-{l["cls"]}" data-step="{l["step"]}"{until} x="{l["x"]:g}" y="{l["y"]:g}" text-anchor="{l["anchor"]}"{net}>{_esc(l["text"])}</text>')
    o.append("</svg>")
    return "".join(o)


def build(cell):
    """Plan, draw and check one cell. Returns dict(svg, facts, rows)."""
    plan = best_plan(cell)
    g = geometry(cell, plan)
    facts = check(cell, plan, g)
    facts["order"] = [((p.gate if p else None), (n.gate if n else None)) for p, n in plan.columns]
    return dict(svg=svg(cell, g, cell.name), facts=facts, rows=describe_rows(plan), geometry=g, plan=plan)


if __name__ == "__main__":
    import sys
    import time
    from cells import library
    lib = library()
    for name in (sys.argv[1:] or lib):
        t0 = time.time()
        try:
            r = build(lib[name])
        except StickError as e:
            print(f"{name:7s} FAILED: {e}")
            continue
        f = r["facts"]
        if r["geometry"]["crowded"]:
            print("   crowded labels:", r["geometry"]["crowded"])
        print(f"{name:7s} cols={f['columns']:2d} spacers={f['spacers']} tracks={f['tracks']} contacts={f['contacts']:2d} "
              f"{time.time() - t0:5.1f}s  p: {' '.join(r['rows']['p'])}   n: {' '.join(r['rows']['n'])}")


def tiles(lib, plans, names):
    """Tiles for the whole-chip map: the same checked drawings, all with one height. Each tile is
    read back and compared with its netlist again, because its geometry was stretched.
    Returns (dict name -> compact geometry, tile height)."""
    need = {"U": 0, "M": 1, "L": 0}
    for n in names:
        for k in need:
            need[k] = max(need[k], plans[n].levels.get(k, 0))
    out, height = {}, None
    layers = ["rail", "pdiff", "ndiff", "poly", "m1"]
    for n in names:
        g = geometry(lib[n], plans[n], tile=need)
        check(lib[n], plans[n], g)
        if height not in (None, g["height"]):
            raise StickError("tiles do not have one height")
        height = g["height"]
        segs = {l: [] for l in layers}
        for s in g["segs"]:
            if s.get("real", True) and s.get("until") is None:
                segs[s["layer"]] += [round(v, 1) for v in (s["x1"], s["y1"], s["x2"], s["y2"])]
        out[n] = dict(w=g["width"], segs=[segs[l] for l in layers],
                      ct=[v for c in g["contacts"] for v in (c["x"], c["y"])],
                      lb=[[l["text"], round(l["x"], 1), round(l["y"], 1), l["anchor"][0], l["cls"]]
                          for l in g["labels"] if not l.get("until")],
                      tags=[[round(v, 1) for v in l["tag"]] for l in g["labels"] if l.get("tag")])
    return out, height
