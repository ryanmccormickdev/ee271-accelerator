#!/usr/bin/env python3
"""Figures for lecture 07. Plain SVG written by hand (no schemdraw needed):

    python3 docs/chip-course/figsrc/07.py      -> docs/chip-course/fig/07/*.svg

Every number is copied from caddy-runs/final-p16-t1.24/ (results.txt and reports/).
Colours follow tools/figlib.py: BLUE = what the figure is about, GREY = context, GREEN = the clock, RED = trouble.
"""
import os

BLUE, RED, GREY, GREEN = "#1f5fbf", "#c0392b", "#686868", "#1e8449"
LIGHTBLUE, LIGHTGREY, LIGHTGREEN = "#dbe7f8", "#ececec", "#dff2e5"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fig", "07")
FONT = 'font-family="Helvetica, Arial, sans-serif"'


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.p = w, h, []

    def rect(self, x, y, w, h, fill="#fff", stroke="#000", sw=1.4, dash=None, rx=0):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        self.p.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="%s" stroke-width="%s" rx="%s"%s/>'
                      % (x, y, w, h, fill, stroke, sw, rx, d))

    def line(self, x1, y1, x2, y2, stroke="#000", sw=1.4, dash=None, arrow=False):
        d = ' stroke-dasharray="%s"' % dash if dash else ""
        self.p.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%s"%s/>'
                      % (x1, y1, x2, y2, stroke, sw, d))
        if arrow:      # a filled arrowhead drawn as a triangle (markers do not render everywhere)
            import math
            ang = math.atan2(y2 - y1, x2 - x1)
            pts = [(x2, y2)] + [(x2 - 10 * math.cos(ang + k), y2 - 10 * math.sin(ang + k)) for k in (0.4, -0.4)]
            self.p.append('<polygon points="%s" fill="%s"/>' % (" ".join("%.1f,%.1f" % q for q in pts), stroke))

    def text(self, x, y, s, size=13, anchor="middle", fill="#000", weight="normal", mono=False):
        fam = 'font-family="Menlo, Consolas, monospace"' if mono else FONT
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.p.append('<text x="%.1f" y="%.1f" font-size="%s" text-anchor="%s" fill="%s" font-weight="%s" %s>%s</text>'
                      % (x, y, size, anchor, fill, weight, fam, s))

    def poly(self, pts, fill="none", stroke="#000", sw=1.4):
        self.p.append('<polyline points="%s" fill="%s" stroke="%s" stroke-width="%s"/>'
                      % (" ".join("%.1f,%.1f" % p for p in pts), fill, stroke, sw))

    def save(self, name):
        os.makedirs(OUT, exist_ok=True)
        head = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
                '<defs><marker id="arr" markerWidth="9" markerHeight="8" refX="8" refY="4" orient="auto">'
                '<path d="M0,0 L9,4 L0,8 z" fill="#000"/></marker></defs>'
                '<rect width="100%%" height="100%%" fill="#fff"/>' % (self.w, self.h, self.w, self.h))
        with open(os.path.join(OUT, name + ".svg"), "w") as f:
            f.write(head + "".join(self.p) + "</svg>\n")
        print("wrote fig/07/%s.svg" % name)


def flop(s, x, y, label, sub):
    """A flip-flop box 90 x 80 with D on the left, Q on the right and the clock triangle."""
    s.rect(x, y, 90, 80, sw=1.6)
    s.text(x + 12, y + 30, "D", 12)
    s.text(x + 78, y + 30, "Q", 12)
    s.poly([(x, y + 56), (x + 10, y + 62), (x, y + 68)], stroke=GREEN)
    s.text(x + 45, y - 22, label, 12, weight="bold")
    s.text(x + 45, y - 7, sub, 11, fill=GREY, mono=True)


# ---------------------------------------------------------------- 1. one path and where its 1.24 ns go
def path():
    s = Svg(760, 430)
    # the circuit
    flop(s, 40, 60, "launch flip-flop", "clk_r_REG116_S6")
    flop(s, 630, 60, "capture flip-flop", "clk_r_REG49_S5")
    s.rect(210, 62, 340, 56, fill=LIGHTBLUE, stroke=BLUE, sw=1.6, rx=8)
    s.text(380, 85, "25 cells of logic, one after another", 13, fill=BLUE, weight="bold")
    s.text(380, 104, "AOI21, OAI21, XNOR2, NAND2 ... MUX2", 11.5, fill=BLUE, mono=True)
    s.line(130, 86, 208, 86, arrow=True)
    s.line(550, 86, 628, 86, arrow=True)
    # clock
    s.line(20, 122, 40, 122, stroke=GREEN)
    s.poly([(20, 122), (20, 165), (610, 165), (610, 122), (630, 122)], stroke=GREEN)
    s.text(325, 182, "clk: the same rising edge reaches every flip-flop at the same moment (the report calls this \"ideal\")",
           11.5, fill=GREEN)
    # the time bar: 0 .. 1.24 ns on 680 px
    x0, w, y = 40, 680, 250
    px = lambda t: x0 + w * t / 1.24
    s.text(x0, y - 34, "One clock period, 1.24 ns, as the timing report splits it", 13, anchor="start", weight="bold")
    segs = [(0, 0.0856, LIGHTGREY, GREY), (0.0856, 1.1683, LIGHTBLUE, BLUE),
            (1.1683, 1.1984, LIGHTGREEN, GREEN), (1.1984, 1.24, LIGHTGREY, GREY)]
    for a, b, fill, stroke in segs:
        s.rect(px(a), y, px(b) - px(a), 34, fill=fill, stroke=stroke)
    s.text(px(0.0428), y - 8, "clock to Q", 11, fill=GREY)
    s.text(px(0.0428), y + 22, "0.0856", 10.5, fill=GREY)
    s.text(px(0.627), y + 22, "through the logic: 1.0827 ns", 13, fill=BLUE, weight="bold")
    # ticks
    for t, lab in ((0, "0"), (1.24, "1.24")):
        s.line(px(t), y + 34, px(t), y + 46, stroke=GREEN)
        s.text(px(t), y + 60, lab, 11.5, fill=GREEN)
    s.text(px(0), y + 75, "rising edge", 11, fill=GREEN, anchor="start")
    s.text(px(1.24), y + 75, "next rising edge", 11, fill=GREEN, anchor="end")
    # zoom on the end of the period: 1.14 .. 1.24 on 680 px
    zy = 368
    zx = lambda t: x0 + w * (t - 1.14) / 0.10
    s.line(px(1.14), y + 34, zx(1.14), zy, stroke=GREY, sw=1, dash="4,3")
    s.line(px(1.24), y + 34, zx(1.24), zy, stroke=GREY, sw=1, dash="4,3")
    s.text(x0 + w / 2, zy - 10, "the last 0.1 ns, enlarged", 11.5, fill=GREY)
    for a, b, fill, stroke in ((1.14, 1.1683, LIGHTBLUE, BLUE), (1.1683, 1.1984, LIGHTGREEN, GREEN),
                               (1.1984, 1.24, LIGHTGREY, GREY)):
        s.rect(zx(a), zy, zx(b) - zx(a), 30, fill=fill, stroke=stroke)
    s.text(zx(1.154), zy + 20, "logic", 12, fill=BLUE)
    s.text(zx(1.18335), zy + 20, "slack 0.0301", 12.5, fill=GREEN, weight="bold")
    s.text(zx(1.2192), zy + 20, "setup time 0.0416", 12, fill=GREY)
    for t, lab in ((1.1683, "1.1683 data arrives"), (1.1984, "1.1984 data must be there"), (1.24, "1.24 edge")):
        s.line(zx(t), zy + 30, zx(t), zy + 40)
        s.text(zx(t), zy + 54, lab, 11, anchor="end" if t > 1.2 else "middle")
    s.save("path")


# ---------------------------------------------------------------- 2. where the area is
def area():
    s = Svg(760, 300)
    x0, w, y = 30, 700, 50
    total = 201734.13
    s.text(x0, y - 16, "The chip: 201,734 µm² of cells", 13, anchor="start", weight="bold")
    pe = 12523.28
    for i in range(16):
        s.rect(x0 + w * i * pe / total, y, w * pe / total, 46, fill=LIGHTBLUE, stroke=BLUE)
        s.text(x0 + w * (i + 0.5) * pe / total, y + 28, str(i), 11.5, fill=BLUE)
    xr = x0 + w * 16 * pe / total
    s.rect(xr, y, w - (xr - x0), 46, fill=LIGHTGREY, stroke=GREY)
    s.text(x0 + w * 8 * pe / total, y + 66, "16 PEs, 12,523 µm² each = 200,372 µm² (99.3%)", 12.5, fill=BLUE)
    s.line(xr + 2, y + 50, xr + 2, y + 86, stroke=GREY, sw=1)
    s.text(x0 + w, y + 100, "controller, buffer, instruction memory logic: 1,362 µm² (0.7%)", 12, fill=GREY, anchor="end")
    # one PE
    y2 = 210
    s.text(x0, y2 - 16, "One PE: 12,523 µm²", 13, anchor="start", weight="bold")
    c = 9320.906 / 12523.28
    s.rect(x0, y2, w * c, 46, fill=LIGHTBLUE, stroke=BLUE)
    s.rect(x0 + w * c, y2, w * (1 - c), 46, fill=LIGHTGREY, stroke=GREY)
    s.text(x0 + w * c / 2, y2 + 20, "combinational cells (the gates)", 12.5, fill=BLUE, weight="bold")
    s.text(x0 + w * c / 2, y2 + 37, "6,829 cells, 9,321 µm² (74%)", 12, fill=BLUE)
    s.text(x0 + w * (c + (1 - c) / 2), y2 + 20, "flip-flops", 12.5, fill=GREY, weight="bold")
    s.text(x0 + w * (c + (1 - c) / 2), y2 + 37, "656, 3,202 µm² (26%)", 12, fill=GREY)
    s.save("area")


# ---------------------------------------------------------------- 3. the three kinds of power
def power():
    s = Svg(760, 250)
    x0, y, sc = 150, 44, 9.0          # 9 px per mW
    rows = [("internal", 59.83, LIGHTGREY, GREY, "59.83 mW   not counted in the figure of merit"),
            ("switching", 2.41, LIGHTBLUE, BLUE, "2.41 mW   counted"),
            ("leakage", 4.30, LIGHTBLUE, BLUE, "4.30 mW   counted")]
    s.text(30, y - 18, "Power of the whole chip, from the Total row of the power report", 13, anchor="start", weight="bold")
    for i, (name, mw, fill, stroke, lab) in enumerate(rows):
        yy = y + i * 52
        s.text(x0 - 12, yy + 23, name, 13, anchor="end", fill=stroke, weight="bold")
        s.rect(x0, yy, mw * sc, 34, fill=fill, stroke=stroke)
        s.text(x0 + mw * sc + 10 if mw < 20 else x0 + 12, yy + 22, lab, 12.5, anchor="start", fill=stroke)
    s.line(x0, y + 156, x0 + 6.71 * sc, y + 156, stroke=BLUE, sw=2)
    s.text(x0, y + 178, "switching + leakage = 6.71 mW: the Power in the figure of merit", 13, anchor="start", fill=BLUE,
           weight="bold")
    s.save("power")


# ---------------------------------------------------------------- 4. the two stages of the script
def bottomup():
    s = Svg(760, 330)
    # stage 1
    s.rect(20, 50, 280, 190, fill="#fff", stroke=BLUE, sw=1.6, rx=8)
    s.text(160, 36, "Stage 1: one PE by itself", 13.5, fill=BLUE, weight="bold")
    s.rect(100, 82, 120, 70, fill=LIGHTBLUE, stroke=BLUE)
    s.text(160, 113, "PE", 15, fill=BLUE, weight="bold")
    s.text(160, 132, "7,485 cells", 11.5, fill=BLUE)
    s.text(160, 178, "clock 1.21 ns (1.24 minus 0.03)", 12)
    s.text(160, 196, "inputs arrive 3/4 of a period late", 12)
    s.text(160, 222, "worst slack +0.0001 ns", 12, fill=GREEN, weight="bold")
    # arrow
    s.line(304, 145, 436, 145, arrow=True, sw=1.8)
    s.text(370, 133, "frozen", 12.5, weight="bold")
    s.text(370, 165, "set_dont_touch", 10.5, mono=True, fill=GREY)
    # stage 2
    s.rect(440, 50, 300, 190, fill="#fff", stroke="#000", sw=1.6, rx=8)
    s.text(590, 36, "Stage 2: top, around 16 frozen copies", 13.5, weight="bold")
    for i in range(16):
        s.rect(456 + (i % 8) * 34, 66 + (i // 8) * 34, 28, 28, fill=LIGHTBLUE, stroke=BLUE, sw=1.1)
    s.rect(456, 140, 266, 26, fill=LIGHTGREY, stroke=GREY)
    s.text(589, 158, "controller, buffer: synthesized here", 11.5, fill=GREY)
    s.text(590, 196, "clock 1.24 ns", 12)
    s.text(590, 222, "worst slack +0.0301 ns", 12, fill=GREEN, weight="bold")
    # reports
    s.line(590, 242, 590, 274, arrow=True, sw=1.8)
    s.text(590, 296, "the staff's reports, written for the whole of top:", 12.5)
    s.text(590, 314, "timing, area, power  →  results.txt", 12.5, weight="bold")
    s.text(160, 276, "the same PE path has 0.03 ns more room", 12, fill=GREEN)
    s.text(160, 294, "inside the chip: 0.0001 + 0.03 = 0.0301", 12, fill=GREEN)
    s.save("bottomup")


if __name__ == "__main__":
    path(); area(); power(); bottomup()
