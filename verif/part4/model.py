"""Python mirror of the three Part 4 blocks (same formulas, statement by statement), run against the
staff's numeric_cases.h expected outputs and the hand-written tests in the three testbenches."""
import re, sys
N_PE = 16
def sx(x, w):  # signed value of the low w bits
    x &= (1 << w) - 1
    return x - (1 << w) if x >> (w - 1) else x
def get(x, w, pos): return (x >> pos) & ((1 << w) - 1)
def setslc(x, w, pos, v): return (x & ~(((1 << w) - 1) << pos)) | ((v & ((1 << w) - 1)) << pos)
LANES = {0: (8, 4), 1: (16, 2)}
def wn(mode): return LANES.get(mode, (32, 1))
def mac_lanes(acc, v, m, p, W, N):
    r = acc
    for k in range(N):
        a = sx(get(v, W, W * k), W); b = sx(get(m, W, W * k), W); lane = sx(get(acc, 2 * W, 2 * W * k), 2 * W)
        nxt = a if p else lane + a * b
        r = setslc(r, 2 * W, 2 * W * k, nxt)
    return r
def rnd_lanes(acc, shift, W, N):
    r = acc
    for k in range(N):
        x = sx(get(acc, 2 * W, 2 * W * k), 2 * W)      # Wide_t x (64-bit signed)
        q = sx(x >> shift, 64)
        rb = st = False
        if shift != 0:
            below = shift - 1
            rb = bool((x >> below) & 1)
            low_mask = ((1 << below) - 1) & (2**64 - 1)
            st = ((x & (2**64 - 1)) & low_mask) != 0
        odd = bool(q & 1)
        if rb and (st or odd): q = sx(q + 1, 64)
        r = setslc(r, 2 * W, 2 * W * k, q)
    return r
def out_lanes(acc, W, N):
    hi = (1 << (W - 1)) - 1; lo = -(1 << (W - 1)); r = 0
    for k in range(N):
        lane = sx(get(acc, 2 * W, 2 * W * k), 2 * W)
        c = hi if lane > hi else lo if lane < lo else lane
        r = setslc(r, W, W * k, c)
    return r
class PE:
    def __init__(s): s.acc = 0
    def step(s, pe, operands, outq):
        opcode = pe & 3; mode = (pe >> 2) & 3; value = (pe >> 4) & 31; W, N = wn(mode)
        if opcode == 1: s.acc = rnd_lanes(s.acc, value, W, N)
        elif opcode == 0:
            if value in (0, 3):
                m, v = operands()
                s.acc = mac_lanes(s.acc, v, m, value == 3, W, N)
            elif value == 2: outq.append(out_lanes(s.acc, W, N))
            elif value == 4: s.acc = 0
class Accel:
    def __init__(s):
        s.mm = [0] * 1024; s.vm = [0] * 1024; s.om = [0] * 1024
        s.pes = [PE() for _ in range(N_PE)]; s.outq = [[] for _ in range(N_PE)]; s.inq = [[] for _ in range(N_PE)]
    def buffer(s, mem):
        op = mem & 3; mode = (mem >> 2) & 3; a = (mem >> 4) & 1023; b = (mem >> 14) & 1023
        if op == 0:
            if mode == 0:
                word = s.vm[b >> 2]; piece = get(word, 8, 8 * (b & 3)); vd = sum(piece << (8 * k) for k in range(4))
            elif mode == 1:
                word = s.vm[b >> 1]; piece = get(word, 16, 16 * (b & 1)); vd = sum(piece << (16 * k) for k in range(2))
            else: vd = s.vm[b]
            for i in range(N_PE): s.inq[i].append((s.mm[(a * N_PE + i) & 1023], vd))
        elif op == 1:
            for i in range(N_PE):
                assert s.outq[i], "DEADLOCK: WRITE with no OUT word waiting from PE %d" % i
                s.om[(a * N_PE + i) & 1023] = s.outq[i].pop(0)
    def run(s, inst):
        mem = inst & 0xFFFFFF; pe = (inst >> 24) & 0x1FF; count = (inst >> 33) & 1023; ainc = (inst >> 43) & 1; binc = (inst >> 44) & 1
        rep = 0
        while True:
            s.buffer_pending = mem
            # the buffer and the PEs run concurrently; READ data must exist before a PE pops it, and an
            # OUT word must exist before WRITE pops it, so: READ first, then the PEs, then WRITE.
            if mem & 3 == 0: s.buffer(mem)
            for i in range(N_PE):
                def operands(i=i):
                    assert s.inq[i], "DEADLOCK: MAC/PASS with no operands for PE %d" % i
                    return s.inq[i].pop(0)
                s.pes[i].step(pe, operands, s.outq[i])
            if mem & 3 == 1: s.buffer(mem)
            a = ((mem >> 4) & 1023) + ainc; b = ((mem >> 14) & 1023) + binc
            mem = setslc(setslc(mem, 10, 4, a), 10, 14, b)
            if rep == count: break
            rep += 1
    def leftovers(s): return sum(map(len, s.inq)), sum(map(len, s.outq))
def numeric(path):
    src = open(path).read(); ok = True
    parts = re.split(r"case (\d+): return Case\{", src)[1:]
    for idx, body in zip(parts[0::2], parts[1::2]):
        m, v, ins, exp = [[int(re.sub(r"[uUlL]+$", "", x.strip()), 16) for x in t.split(",") if x.strip()] for t in re.findall(r"\{([^{}]*)\}", body)[:4]]
        acc = ACC          # the testbench reuses ONE accelerator for everything, in order
        for i, w in enumerate(m): acc.mm[i] = w
        for i, w in enumerate(v): acc.vm[i] = w
        for w in ins: acc.run(w)
        bad = [(i, hex(e), hex(acc.om[i])) for i, e in enumerate(exp) if acc.om[i] != e]
        print("numeric case %s: %d outputs, %d mismatches %s, leftover (operands, outputs) %s" % (idx, len(exp), len(bad), bad[:4], acc.leftovers()))
        ok &= not bad
    return ok
def inst(memop, memmode, a, b, peop, pemode, value, count=0, ainc=0, binc=0):
    mem = memop | (memmode << 2) | (a << 4) | (b << 14); pe = peop | (pemode << 2) | (value << 4)
    return mem | (pe << 24) | (count << 33) | (ainc << 43) | (binc << 44)
ACC = Accel(); ok = True
# ---- Accelerator/testbench.cpp hand-written program (run before the numeric cases, same accelerator)
for k, (mw, vw) in enumerate([(5, 10), (0x00050004, 0x00030002), (0x01010101, 0x04030201)]):
    for j in range(6):
        for i in range(N_PE): ACC.mm[k * N_PE * 6 + j * N_PE + i] = mw
        ACC.vm[k * 6 + j] = vw
for k, mode in enumerate([2, 1, 0]):       # INT32, INT16, INT8
    ACC.run(inst(2, 0, 0, 0, 0, mode, 4))                              # NOP + CLR
    ACC.run(inst(0, mode, 6 * k, 6 * k, 0, mode, 0, count=5, ainc=1, binc=1))   # READ + MAC x6
    ACC.run(inst(1, mode, k, k, 0, mode, 2))                           # WRITE + OUT
for k, e in enumerate([5 * 10 * 6, 9830520, 336860180]):
    got = [ACC.om[k * N_PE + i] for i in range(N_PE)]
    print("accelerator test %d: expected %d, got %s -> %s" % (k, e, sorted(set(got)), "PASS" if set(got) == {e} else "FAIL")); ok &= set(got) == {e}
ok &= numeric(sys.argv[1])
# ---- ProcessingElement/testbench.cpp streams
def pe_stream(steps):
    p = PE(); q = []
    for pe, ops in steps: p.step(pe, (lambda ops=ops: (ops[1], ops[0])), q)   # ops = (vector, matrix)
    return q
P = lambda op, sub, mode: op | (mode << 2) | (sub << 4)
tests = [([(P(0,4,2),None),(P(0,0,2),(7,8)),(P(0,1,2),None),(P(0,2,2),None)], 56),
         ([(P(0,4,2),None),(P(0,3,2),(200,0)),(P(0,2,2),None)], 200),
         ([(P(0,4,2),None),(P(0,3,2),(1000,0)),(P(1,4,2),None),(P(0,2,2),None)], 1000 >> 4),
         ([(P(0,4,1),None),(P(0,0,1),(0x00030002,0x00050004)),(P(0,2,1),None)], 0x000F0008),
         ([(P(0,4,0),None),(P(0,0,0),(0x04030201,0x08070605)),(P(0,2,0),None)], 0x20150C05)]
for n, (steps, e) in enumerate(tests, 1):
    got = pe_stream(steps); print("PE stream %d: expected %#x got %s -> %s" % (n, e, [hex(g) for g in got], "PASS" if got == [e] else "FAIL")); ok &= got == [e]
# ---- MainBuffer/testbench.cpp
B = Accel()
for i in range(N_PE): B.mm[i] = 101 + i
B.vm[0] = 202; B.vm[1] = 0xABCD1234; B.vm[2] = 0x11223344
for (mode, b, ev) in [(2, 0, 202), (1, 2, 0x12341234), (0, 10, 0x22222222)]:
    B.buffer(0 | (mode << 2) | (0 << 4) | (b << 14))
    got = [B.inq[i].pop(0) for i in range(N_PE)]
    good = all(g == (101 + i, ev) for i, g in enumerate(got)); print("buffer READ mode %d offset %d -> %s" % (mode, b, "PASS" if good else "FAIL")); ok &= good
for i in range(N_PE): B.outq[i].append(303 + i)
B.buffer(1 | (2 << 2) | (5 << 4)); good = all(B.om[N_PE * 5 + i] == 303 + i for i in range(N_PE)); print("buffer WRITE ->", "PASS" if good else "FAIL"); ok &= good
print("ALL PASS" if ok else "SOMETHING FAILED")
