#!/usr/bin/env python3
"""Turn a VCD from docs/part2-rtl-src/record.sh into one row per clock cycle (values settled just before each rising edge)."""
import sys, json, re

def parse(path):
    scope, ids, names = [], {}, {}
    changes = []  # (time, id, value)
    t = 0
    with open(path) as f:
        header = True
        for line in f:
            line = line.strip()
            if not line: continue
            if header:
                p = line.split()
                if p[0] == '$scope': scope.append(p[2])
                elif p[0] == '$upscope': scope.pop()
                elif p[0] == '$var':
                    full = '.'.join(scope + [p[4]])
                    ids.setdefault(p[3], []).append(full); names[full] = (p[3], int(p[2]))
                elif p[0] == '$enddefinitions': header = False
                continue
            if line[0] == '#': t = int(line[1:])
            elif line[0] in '01xz': changes.append((t, line[1:], line[0]))
            elif line[0] == 'b':
                v, i = line[1:].split(); changes.append((t, i, v))
    return names, changes

def main(vcd, out):
    names, changes = parse(vcd)
    clk_id = names['tb_top.clk'][0]
    cur, rows, i = {}, [], 0
    # walk in time order; at each rising clk edge, snapshot the values that held BEFORE the edge
    by_time = {}
    for t, i_, v in changes: by_time.setdefault(t, []).append((i_, v))
    for t in sorted(by_time):
        evs = by_time[t]
        rising = any(i_ == clk_id and v == '1' for i_, v in evs) and cur.get(clk_id) == '0'
        if rising: rows.append((t, dict(cur)))
        for i_, v in evs: cur[i_] = v
    def val(snap, name):
        i_, w = names[name]; v = snap.get(i_, 'x')
        if set(v) - set('01'): return None
        return int(v, 2)
    json.dump({'names': {n: w for n, (_, w) in names.items()},
               'rows': [{'t': t, **{n: val(s, n) for n in names}} for t, s in rows]}, open(out, 'w'))
    print(len(rows), 'cycles')

if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
