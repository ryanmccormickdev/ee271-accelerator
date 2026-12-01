"""A small reader for structural Verilog: the gate-level netlist a synthesis tool writes
(`write -format verilog -hierarchy` in Design Compiler).

It handles what such a file contains and nothing more: modules, input/output/wire declarations
with optional ranges, cell and module instances with named port connections, `assign` between
nets, escaped identifiers (\\name[3] up to the next white space), bit and part selects,
concatenations and sized constants. Anything else stops the build with the line number, so a
construct this reader does not understand can never be silently skipped. Stdlib only.

Every net is one bit, named `wire` or `bus[7]`; an escaped name keeps its text (`opd_inst[mode][1]`).
Constants are the nets "0" and "1".
"""
import re

TOKEN = re.compile(r"""
    (?P<ws>\s+|//[^\n]*|/\*.*?\*/)
  | (?P<esc>\\\S+)
  | (?P<const>\d+'[bBhHdDoO][0-9a-fA-FxXzZ_]+)
  | (?P<id>[A-Za-z_][A-Za-z0-9_$]*)
  | (?P<num>\d+)
  | (?P<p>[()\[\]{},;.:=])
""", re.S | re.X)


class VerilogError(Exception):
    pass


class Module:
    def __init__(self, name):
        self.name = name
        self.ports = []          # (port name, [bit nets, most significant first])
        self.direction = {}      # net or bus name -> "input" / "output"
        self.ranges = {}         # bus name -> (msb, lsb)
        self.cells = []          # (type, instance name, {pin: [bit nets]})
        self.assigns = []        # (lhs bits, rhs bits)


def _tokens(text):
    pos, line, out = 0, 1, []
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise VerilogError(f"line {line}: cannot read {text[pos:pos + 20]!r}")
        kind = m.lastgroup
        if kind != "ws":
            out.append((kind, m.group()[1:] if kind == "esc" else m.group(), line))
        line += m.group().count("\n")
        pos = m.end()
    return out


class _Parser:
    def __init__(self, text):
        self.t = _tokens(text)
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("eof", "", -1)

    def take(self, value=None, kind=None):
        tok = self.peek()
        if (value is not None and tok[1] != value) or (kind is not None and tok[0] != kind) or tok[0] == "eof":
            raise VerilogError(f"line {tok[2]}: expected {value or kind}, found {tok[1]!r}")
        self.i += 1
        return tok

    def name(self):
        tok = self.peek()
        if tok[0] not in ("id", "esc"):
            raise VerilogError(f"line {tok[2]}: expected a name, found {tok[1]!r}")
        self.i += 1
        return tok

    def bits(self, mod):
        """One net expression as a list of bit nets, most significant first."""
        tok = self.peek()
        if tok[1] == "{":
            self.take("{")
            out = self.bits(mod)
            while self.peek()[1] == ",":
                self.take(",")
                out += self.bits(mod)
            self.take("}")
            return out
        if tok[0] == "const":
            self.i += 1
            m = re.fullmatch(r"(\d+)'([bBhHdDoO])([0-9a-fA-F_]+)", tok[1])
            if not m:
                raise VerilogError(f"line {tok[2]}: constant {tok[1]} has x or z bits")
            width, base = int(m.group(1)), {"b": 2, "h": 16, "d": 10, "o": 8}[m.group(2).lower()]
            value = int(m.group(3).replace("_", ""), base)
            return [str((value >> k) & 1) for k in range(width - 1, -1, -1)]
        kind, nm, line = self.name()
        if self.peek()[1] == "[":
            self.take("[")
            hi = int(self.take(kind="num")[1])
            lo = hi
            if self.peek()[1] == ":":
                self.take(":")
                lo = int(self.take(kind="num")[1])
            self.take("]")
            if nm not in mod.ranges:
                raise VerilogError(f"line {line}: {nm} is indexed but was not declared as a bus")
            step = -1 if hi >= lo else 1
            return [f"{nm}[{k}]" for k in range(hi, lo + step, step)]
        if nm in mod.ranges:
            msb, lsb = mod.ranges[nm]
            step = -1 if msb >= lsb else 1
            return [f"{nm}[{k}]" for k in range(msb, lsb + step, step)]
        return [nm]

    def module(self):
        self.take("module")
        mod = Module(self.name()[1])
        header = []                         # port names in order, or (name, token index of its expression)
        self.take("(")
        while self.peek()[1] != ")":
            if self.peek()[1] == ".":
                self.take(".")
                pname = self.name()[1]
                self.take("(")
                start, depth = self.i, 0
                while not (self.peek()[1] == ")" and depth == 0):
                    depth += {"{": 1, "}": -1, "(": 1, ")": -1}.get(self.peek()[1], 0)
                    self.i += 1
                header.append((pname, start, self.i))
                self.take(")")
            else:
                header.append((self.name()[1], None, None))
            if self.peek()[1] == ",":
                self.take(",")
        self.take(")")
        self.take(";")
        while self.peek()[1] != "endmodule":
            kind, word, line = self.peek()
            if word in ("input", "output", "wire", "inout"):
                self.i += 1
                rng = None
                if self.peek()[1] == "[":
                    self.take("[")
                    msb = int(self.take(kind="num")[1])
                    self.take(":")
                    lsb = int(self.take(kind="num")[1])
                    self.take("]")
                    rng = (msb, lsb)
                while True:
                    nm = self.name()[1]
                    if rng:
                        if mod.ranges.setdefault(nm, rng) != rng:
                            raise VerilogError(f"line {line}: {nm} declared with two ranges")
                    if word != "wire":
                        mod.direction[nm] = word
                    if self.peek()[1] != ",":
                        break
                    self.take(",")
                self.take(";")
            elif word == "assign":
                self.i += 1
                lhs = self.bits(mod)
                self.take("=")
                rhs = self.bits(mod)
                self.take(";")
                if len(lhs) != len(rhs):
                    raise VerilogError(f"line {line}: assign of different widths")
                mod.assigns.append((lhs, rhs))
            elif kind in ("id", "esc"):
                ctype = self.name()[1]
                iname = self.name()[1]
                self.take("(")
                conn = {}
                while self.peek()[1] != ")":
                    self.take(".")
                    pin = self.name()[1]
                    self.take("(")
                    conn[pin] = [] if self.peek()[1] == ")" else self.bits(mod)
                    self.take(")")
                    if self.peek()[1] == ",":
                        self.take(",")
                self.take(")")
                self.take(";")
                mod.cells.append((ctype, iname, conn))
            else:
                raise VerilogError(f"line {line}: unexpected {word!r}")
        self.take("endmodule")
        # ports, now that the declarations are known
        for pname, a, b in header:
            if a is None:
                save, self.i = self.i, 0
                self.t, toks = [("id", pname, 0)], self.t
                bits = self.bits(mod)
                self.t, self.i = toks, save
            else:
                save, self.i = self.i, a
                bits = self.bits(mod)
                if self.i != b:
                    raise VerilogError(f"port {pname} of {mod.name}: could not read its expression")
                self.i = save
            mod.ports.append((pname, bits))
        return mod


def read(text):
    """All modules of a netlist file, by name."""
    p = _Parser(text)
    mods = {}
    while p.peek()[0] != "eof":
        m = p.module()
        if m.name in mods:
            raise VerilogError(f"module {m.name} appears twice")
        mods[m.name] = m
    return mods
