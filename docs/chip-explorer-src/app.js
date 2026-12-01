/* Chip explorer. All data is window.CHIP, written by build.py from the synthesis reports, the RTL
   and the checked cell netlists. This file only draws and reacts; it computes no result except
   sums and shares of reported numbers, and it says so on the page where it does. */
(function () {
  'use strict';
  var D = window.CHIP;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var LEVELS = ['chip', 'pe', 'path', 'cell'], HOME = D.map ? 'map' : 'chip';
  var st = { block: 'pe:0', sec: 'opreg', path: 0, cell: D.cell_order[0], state: 0, step: 5, from: null };

  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function int(n) { return Math.round(n).toLocaleString('en-US'); }
  function um2(a, d) { return a.toLocaleString('en-US', { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }) + ' µm²'; }
  function mw(uw, d) { return (uw / 1000).toFixed(d == null ? 2 : d) + ' mW'; }
  function uw(v) { return v.toFixed(1) + ' µW'; }
  function ns(v, d) { return v.toFixed(d == null ? 4 : d) + ' ns'; }
  function ps(v) { return Math.round(v * 1000) + ' ps'; }
  function pct(a, b) { return (100 * a / b).toFixed(1) + '%'; }
  function svgEl(tag, attrs, text) {
    var e = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }
  function code(snips) {
    return snips.map(function (s) {
      var body = s.lines.map(function (l, i) { return '<span class="ln">' + (s.start + i) + '</span>' + esc(l); }).join('\n');
      return '<p class="src">' + esc(s.file) + ', lines ' + s.start + ' to ' + (s.start + s.lines.length - 1) + '</p><pre class="code" tabindex="0">' + body + '</pre>';
    }).join('');
  }
  function table(rows, head) {
    var h = head ? '<thead><tr>' + head.map(function (c, i) { return '<th' + (i ? ' class="num"' : '') + '>' + c + '</th>'; }).join('') + '</tr></thead>' : '';
    return '<div class="tscroll"><table class="ref">' + h + '<tbody>' + rows.map(function (r) {
      return '<tr>' + r.map(function (c, i) { return i ? '<td class="num">' + c + '</td>' : '<th scope="row">' + c + '</th>'; }).join('') + '</tr>';
    }).join('') + '</tbody></table></div>';
  }
  function activate(el, fn) {
    el.setAttribute('tabindex', '0');
    el.setAttribute('role', 'button');
    el.addEventListener('click', fn);
    el.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fn(e); } });
  }
  function arrow(svg, pts, label, lx, ly, anchor) {
    var d = 'M' + pts.map(function (p) { return p[0] + ' ' + p[1]; }).join('L');
    svg.appendChild(svgEl('path', { 'class': 'wire', d: d }));
    var a = pts[pts.length - 2], b = pts[pts.length - 1];
    var ang = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
    svg.appendChild(svgEl('path', { 'class': 'arrow', d: 'M0 0L-8 -4L-8 4Z', transform: 'translate(' + b[0] + ' ' + b[1] + ') rotate(' + ang + ')' }));
    if (label) svg.appendChild(svgEl('text', { 'class': 't-xs', x: lx, y: ly, 'text-anchor': anchor || 'start' }, label));
  }

  /* ================================================================ 1 CHIP */
  function drawChip() {
    var c = D.chip, svg = $('#chipsvg');
    svg.textContent = '';
    var n = c.pe.count, cols = Math.ceil(Math.sqrt(n)), rows = Math.ceil(n / cols), gap = n > 36 ? 3 : 6;
    var gridW = 346, side = (gridW - gap * (cols - 1)) / cols, scale = side / Math.sqrt(c.pe.total);   // px per µm
    var gx = 296, gy = 30, gridH = rows * side + gap * (rows - 1);
    var H = Math.max(gy + gridH + 46, 380);
    svg.setAttribute('viewBox', '0 0 652 ' + H);
    // memories: dashed placeholders
    var memY = { IMEM: 30, MEM0: 128, MEM1: 204, MEM2: Math.min(gy + gridH - 52, 300) }, my = 30;
    c.mems.slice().sort(function (a, b) { return a.tag < b.tag ? -1 : 1; }).forEach(function (m) {
      var y = memY[m.tag] != null ? memY[m.tag] : (my += 70);
      m._y = y;
      var g = svgEl('g', { 'class': 'blk mem', 'data-block': 'mem:' + m.tag, 'aria-label': m.tag + ', ' + m.role + ', a black box with no area in the report' });
      g.appendChild(svgEl('rect', { 'class': 'box', x: 8, y: y, width: 132, height: 52, rx: 3 }));
      g.appendChild(svgEl('text', { 'class': 't-b', x: 74, y: y + 20, 'text-anchor': 'middle' }, m.tag));
      g.appendChild(svgEl('text', { 'class': 't-xs', x: 74, y: y + 34, 'text-anchor': 'middle' }, m.role));
      g.appendChild(svgEl('text', { 'class': 't-xs', x: 74, y: y + 46, 'text-anchor': 'middle' }, int(m.words) + ' × ' + m.width + ' bits'));
      svg.appendChild(g);
    });
    // glue: a square with the right area
    var gs = Math.sqrt(c.glue.total) * scale, gcx = 216, glx = gcx - gs / 2, gly = 56 - gs / 2;
    var gg = svgEl('g', { 'class': 'blk', 'data-block': 'glue', 'aria-label': 'Controller, buffer and program counter, ' + um2(c.glue.total) });
    gg.appendChild(svgEl('rect', { 'class': 'box glue', x: glx, y: gly, width: gs, height: gs }));
    gg.appendChild(svgEl('rect', { x: glx - 8, y: gly - 8, width: gs + 16, height: gs + 16, fill: 'transparent' }));
    svg.appendChild(gg);
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: gcx, y: gly - 20, 'text-anchor': 'middle' }, 'controller,'));
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: gcx, y: gly - 9, 'text-anchor': 'middle' }, 'buffer logic'));
    // PEs: squares with the right area; the lower band is the share of flip-flops
    for (var i = 0; i < n; i++) {
      var x = gx + (i % cols) * (side + gap), y = gy + Math.floor(i / cols) * (side + gap), sh = side * c.pe.seq / c.pe.total;
      var g = svgEl('g', { 'class': 'blk', 'data-block': 'pe:' + i, 'aria-label': 'Processing element ' + i + ', ' + um2(c.pe.total) });
      g.appendChild(svgEl('rect', { 'class': 'pe-comb', x: x, y: y, width: side, height: side - sh }));
      g.appendChild(svgEl('rect', { 'class': 'pe-seq', x: x, y: y + side - sh, width: side, height: sh }));
      g.appendChild(svgEl('rect', { 'class': 'box', x: x, y: y, width: side, height: side, style: 'fill:transparent' }));
      if (side > 30) g.appendChild(svgEl('text', { 'class': side > 60 ? 't-sm' : 't-xs', x: x + side / 2, y: y + (side - sh) / 2 + 4, 'text-anchor': 'middle' }, 'PE ' + i));
      svg.appendChild(g);
    }
    // signal flow
    var mem = {};
    c.mems.forEach(function (m) { mem[m.tag] = m; });
    if (mem.IMEM) arrow(svg, [[140, mem.IMEM._y + 26], [glx - 2, mem.IMEM._y + 26]], 'instructions', 144, mem.IMEM._y + 20);
    arrow(svg, [[glx + gs, 56], [gx - 3, 56]], 'what to do', glx + gs + 6, 50);
    if (mem.MEM0) arrow(svg, [[gcx, gly + gs], [gcx, mem.MEM0._y + 40], [143, mem.MEM0._y + 40]], 'addresses', gcx + 5, mem.MEM0._y - 8);
    if (mem.MEM1) arrow(svg, [[gcx, mem.MEM0 ? mem.MEM0._y + 40 : gly + gs], [gcx, mem.MEM1._y + 40], [143, mem.MEM1._y + 40]]);
    if (mem.MEM0) arrow(svg, [[140, mem.MEM0._y + 16], [gx - 3, mem.MEM0._y + 16]], 'matrix word', gcx + 8, mem.MEM0._y + 11);
    if (mem.MEM1) arrow(svg, [[140, mem.MEM1._y + 16], [gx - 3, mem.MEM1._y + 16]], 'vector word', gcx + 8, mem.MEM1._y + 11);
    if (mem.MEM2) arrow(svg, [[gx - 3, mem.MEM2._y + 26], [143, mem.MEM2._y + 26]], 'results', gcx + 8, mem.MEM2._y + 21);
    // scale bar
    var bar = 100 * scale, by = gy + gridH + 18;
    svg.appendChild(svgEl('path', { 'class': 'clk', d: 'M' + gx + ' ' + (by - 4) + 'V' + (by + 4) + 'M' + gx + ' ' + by + 'H' + (gx + bar) + 'M' + (gx + bar) + ' ' + (by - 4) + 'V' + (by + 4) }));
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: gx + bar + 6, y: by + 3.5 }, '100 µm (for the solid blocks)'));
    $$('.blk', svg).forEach(function (g) { activate(g, function () { st.block = g.getAttribute('data-block'); chipPanel(); }); });

    $('#chiplegend').innerHTML =
      '<span><span class="sw" style="background:color-mix(in srgb, var(--pe) 26%, var(--paper-3))"></span>logic gates (combinational cells)</span>' +
      '<span><span class="sw" style="background:color-mix(in srgb, var(--m0) 55%, var(--paper-3))"></span>flip-flops (sequential cells)</span>' +
      '<span><span class="sw" style="background:color-mix(in srgb, var(--ctl) 55%, var(--paper-3))"></span>controller and buffer logic</span>' +
      '<span><span class="sw" style="border-style:dashed;background:none"></span>memory: black box, no area reported</span>';
    $('#chipcap').innerHTML = '<b>Solid blocks are to scale by cell area.</b> Each PE is a square of ' + um2(c.pe.total) +
      '; its lower band is the share taken by flip-flops (' + pct(c.pe.seq, c.pe.total) + '). The arrangement is ours: synthesis places nothing, and a real layout adds room for wires. The dashed memories are placeholders of no particular size.';

    var q = c.qor, p = c.power, items = [
      ['Clock period', ns(c.period, 2), 'the target the tool was given'],
      ['Worst slack', (c.worst.slack >= 0 ? '+' : '') + ns(c.worst.slack), c.worst.met ? 'timing met: ' + q.violating + ' violating paths' : 'timing NOT met'],
      ['Cell area', um2(c.area.total_area), int(c.area.comb_area) + ' logic + ' + int(c.area.seq_area) + ' flip-flops'],
      ['Standard cells', int(q.leaf_cells), int(q.comb_cells) + ' logic, ' + int(q.seq_cells) + ' sequential'],
      ['Buffers and inverters', int(q.bufinv_cells), int(q.inv_cells) + ' inverters, ' + int(q.buf_cells) + ' buffers'],
      ['Wires (nets)', int(q.nets), ''],
      ['Reported power', mw(p.total), mw(p.internal) + ' internal + ' + mw(p.switching) + ' switching + ' + mw(p.leakage) + ' leakage']
    ];
    if (c.fom) items.push(['Figure of merit', c.fom.fom.toFixed(1), 'lower is better; see below']);
    $('#chipstats').innerHTML = items.map(function (it) { return '<div><dt>' + it[0] + '</dt><dd>' + it[1] + (it[2] ? '<small>' + it[2] + '</small>' : '') + '</dd></div>'; }).join('');

    var reg = p.groups.register, notes = '';
    notes += '<div class="note"><p><b>How to read the power number.</b> The tool did not run a real program. It assumed its default activity on every input ' +
      (p.unannotated ? '(the report says so: the inputs are "unannotated") ' : '') + 'and worked out an estimate, at ' + p.voltage + ' V. Of the ' + mw(p.total) + ', ' + mw(reg.total) +
      ' (' + reg.pct.toFixed(1) + '%) is charged to the flip-flops, almost all of it <b>internal power</b>: what a cell burns inside itself, here mostly because the clock pin of every flip-flop toggles every cycle. ' +
      '<b>Switching power</b> (' + mw(p.switching) + ') is what it costs to charge and discharge the wires between cells. <b>Leakage</b> (' + mw(p.leakage) + ') flows even when nothing moves.</p></div>';
    if (c.fom) {
      var f = c.fom, cyc = f.cycles[0] + f.cycles[1] + f.cycles[2];
      notes += '<div class="note ok"><p><b>Figure of merit: ' + f.fom.toFixed(1) + '.</b> The course scores a design by (run time)<sup>2.3</sup> × area × power × 10<sup>−15</sup>, lower is better. ' +
        'Run time is the cycle count of three test programs (' + int(f.cycles[0]) + ' + ' + int(f.cycles[1]) + ' + ' + int(f.cycles[2]) + ' = ' + int(cyc) + ' cycles) times the ' + ns(c.period, 2) +
        ' clock. Power here counts switching + leakage only: ' + f.power_mw.toFixed(2) + ' mW. Area is the ' + um2(c.area.total_area) + ' above. ' +
        'The cycle counts and the scoring rule are not in the synthesis reports; they come from the project log (docs/experiments.md, row ' + esc(f.row) + ').</p></div>';
    }
    $('#chipnotes').innerHTML = notes;
    chipPanel();
  }

  function chipPanel() {
    var c = D.chip, b = st.block, h = '';
    $$('#chipsvg .blk').forEach(function (g) { g.classList.toggle('sel', g.getAttribute('data-block') === b); });
    if (b.indexOf('pe:') === 0) {
      var i = +b.slice(3), blk = D.blocks.pe, pw = c.pe.power[i];
      h += '<p class="kicker">Block</p><h3>' + blk.title + ' ' + i + ' <span class="muted">of ' + c.pe.count + '</span></h3>';
      h += blk.what.map(function (p) { return '<p>' + p + '</p>'; }).join('');
      h += table([
        ['Cell area', um2(c.pe.total, 1)],
        ['&nbsp; logic gates', um2(c.pe.comb, 1)],
        ['&nbsp; flip-flops', um2(c.pe.seq, 1)],
        ['Share of the chip\'s cell area', c.pe.pct.toFixed(1) + '%'],
        ['All ' + c.pe.count + ' PEs together', pct(c.pe.count * c.pe.total, c.area.total_area)],
        ['Standard cells', int(c.pe.cells)],
        ['&nbsp; logic / sequential', int(c.pe.comb_cells) + ' / ' + int(c.pe.seq_cells)],
        ['Reported power, this PE', mw(pw.total)],
        ['&nbsp; internal / switching / leakage', mw(pw.internal) + ' / ' + uw(pw.switching) + ' / ' + uw(pw.leakage)]
      ], ['One PE', 'from the reports']);
      h += '<p class="cap">Area and power are the rows of this PE in the hierarchical reports. The cell counts are from the report of the PE synthesized by itself; it is the same netlist (its area matches to the last digit).</p>';
      h += '<p><button id="zoompe">Zoom into the PE &#8594;</button></p>' + code(blk.snippets);
    } else if (b === 'glue') {
      var g = D.blocks.glue;
      h += '<p class="kicker">Block</p><h3>' + g.title + '</h3>' + g.what.map(function (p) { return '<p>' + p + '</p>'; }).join('');
      h += table([
        ['Cell area', um2(c.glue.total, 1)],
        ['&nbsp; logic gates', um2(c.glue.comb, 1)],
        ['&nbsp; flip-flops', um2(c.glue.seq, 1)],
        ['Share of the chip\'s cell area', pct(c.glue.total, c.area.total_area)],
        ['Standard cells (by subtraction)', int(c.glue.cells)],
        ['Reported power (by subtraction)', 'about ' + mw(c.glue.power_rest, 1)]
      ], ['Everything outside the PEs', 'from the reports']);
      h += '<p class="cap">The cell count is the chip\'s ' + int(c.qor.leaf_cells) + ' cells minus ' + c.pe.count + ' × ' + int(c.pe.cells) +
        '. The power is the chip total minus the PEs and the memory outputs; the hierarchical power report rounds to three digits, so it is only good to about a tenth of a milliwatt.</p>' + code(g.snippets);
    } else {
      var tag = b.slice(4), m = c.mems.filter(function (x) { return x.tag === tag; })[0], mb = D.blocks.mem;
      h += '<p class="kicker">Black box</p><h3>' + esc(m.tag) + ': ' + esc(m.role) + '</h3>' + mb.what.map(function (p) { return '<p>' + p + '</p>'; }).join('');
      h += table([
        ['Size', int(m.words) + ' words × ' + m.width + ' bits'],
        ['Area in the report', um2(0) + ' (black box)'],
        ['Switching power of the wires it drives', uw(m.switching)]
      ], [esc(m.inst.split('/').pop()), 'from the reports']);
      h += code(mb.snippets);
    }
    $('#chippanel').innerHTML = h;
    var z = $('#zoompe');
    if (z) z.addEventListener('click', function () { location.hash = '#pe'; });
  }

  /* ================================================================ 2 PE */
  var PEL = {
    opreg: { x: 98, y: 96, w: 104, h: 120, t: ['Operand', 'registers', '+ isolation'], reg: 1 },
    lanes: { x: 232, y: 96, w: 80, h: 120, t: ['Lane', 'select'] },
    mult: { x: 342, y: 70, w: 118, h: 172, t: ['4 multipliers'] },
    pipe: { x: 490, y: 96, w: 66, h: 120, t: ['Product', 'registers'], reg: 1 },
    adder: { x: 606, y: 40, w: 124, h: 44, t: ['Lane adder'] },
    rnd: { x: 606, y: 100, w: 124, h: 44, t: ['Rounder'] },
    clamp: { x: 606, y: 160, w: 124, h: 44, t: ['Clamp'] },
    acc: { x: 606, y: 236, w: 124, h: 50, t: ['Accumulator'], reg: 1 },
    out: { x: 606, y: 318, w: 124, h: 44, t: ['Output register'], reg: 1 },
    decode: { x: 342, y: 300, w: 214, h: 50, t: ['Instruction decode registers'], reg: 1 }
  };
  function drawPE() {
    var svg = $('#pesvg'), pe = D.pe;
    svg.textContent = '';
    svg.setAttribute('viewBox', '0 0 790 384');
    svg.appendChild(svgEl('rect', { 'class': 'band', x: 92, y: 10, width: 116, height: 18, rx: 3 }));
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: 150, y: 23, 'text-anchor': 'middle' }, 'catch the operands'));
    svg.appendChild(svgEl('rect', { 'class': 'band', x: 226, y: 10, width: 336, height: 18, rx: 3 }));
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: 394, y: 23, 'text-anchor': 'middle' }, 'multiply, spread over ' + (pe.lat - 1) + (pe.lat === 2 ? ' cycle' : ' cycles') + ' by retiming'));
    svg.appendChild(svgEl('rect', { 'class': 'band', x: 600, y: 10, width: 136, height: 18, rx: 3 }));
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: 668, y: 23, 'text-anchor': 'middle' }, 'update the accumulator'));
    // wires first
    arrow(svg, [[6, 132], [96, 132]], 'matrix_input', 6, 126);
    arrow(svg, [[6, 166], [96, 166]], 'vector_input', 6, 160);
    arrow(svg, [[6, 200], [96, 200]], 'opd_inst, valid', 6, 194);
    arrow(svg, [[202, 156], [230, 156]]);
    arrow(svg, [[312, 156], [340, 156]]);
    arrow(svg, [[460, 156], [488, 156]]);
    arrow(svg, [[556, 156], [576, 156], [576, 52], [604, 52]], 'product', 560, 176);
    arrow(svg, [[730, 62], [752, 62], [752, 252], [732, 252]]);                   // adder -> acc
    arrow(svg, [[730, 122], [752, 122]]);                                         // rounder joins
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: 757, y: 160 }, 'next'));
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: 757, y: 171 }, 'value'));
    arrow(svg, [[606, 262], [588, 262], [588, 72], [604, 72]]);                   // acc -> adder (feedback)
    arrow(svg, [[588, 122], [604, 122]]);
    arrow(svg, [[588, 182], [604, 182]]);
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: 584, y: 226, 'text-anchor': 'end' }, 'acc'));
    arrow(svg, [[730, 182], [742, 182], [742, 340], [732, 340]]);                 // clamp -> out
    arrow(svg, [[6, 325], [340, 325]], 'pe_inst, valid (one cycle early)', 6, 319);
    arrow(svg, [[556, 325], [574, 325], [574, 276], [604, 276]], 'flags, mode, shift', 452, 366);
    arrow(svg, [[730, 352], [786, 352]], 'vector_output', 786, 374, 'end');
    pe.sections.forEach(function (s) {
      var L = PEL[s.id];
      if (!L) return;
      var g = svgEl('g', { 'class': 'blk' + (L.reg ? ' reg' : ''), 'data-sec': s.id, 'aria-label': s.title });
      g.appendChild(svgEl('rect', { 'class': 'box', x: L.x, y: L.y, width: L.w, height: L.h, rx: 3 }));
      if (s.id === 'mult') {
        g.appendChild(svgEl('text', { 'class': 't-b', x: L.x + L.w / 2, y: L.y + 17, 'text-anchor': 'middle' }, L.t[0]));
        pe.mult_table.slice(1).forEach(function (row, k) {
          g.appendChild(svgEl('rect', { x: L.x + 10, y: L.y + 28 + k * 35, width: L.w - 20, height: 28, rx: 2, fill: 'none', stroke: 'var(--muted)', 'stroke-width': 1 }));
          g.appendChild(svgEl('text', { 'class': 't-sm', x: L.x + L.w / 2, y: L.y + 46 + k * 35, 'text-anchor': 'middle' }, row[0].replace(/ x /g, ' × ')));
        });
      } else {
        var top = L.y + L.h / 2 - (L.t.length - 1) * 7.5 + 4 - (s.id === 'pipe' ? 24 : 0);
        L.t.forEach(function (line, k) { g.appendChild(svgEl('text', { 'class': 't-b', x: L.x + L.w / 2, y: top + k * 15, 'text-anchor': 'middle' }, line)); });
        if (s.id === 'pipe') {
          for (var k = 0; k < pe.lat - 1; k++) {
            g.appendChild(svgEl('rect', { 'class': 'regbar', x: L.x + L.w / 2 - ((pe.lat - 1) * 14 - 4) / 2 + k * 14, y: L.y + 62, width: 10, height: 44 }));
          }
        }
      }
      if (L.reg) g.appendChild(svgEl('path', { 'class': 'clk', d: 'M' + (L.x + 6) + ' ' + (L.y + L.h) + 'l6 -9l6 9' }));
      svg.appendChild(g);
      activate(g, function () { st.sec = s.id; pePanel(); });
    });

    var a = pe.area, bitsRows = pe.sections.filter(function (s) { return s.ff; }).map(function (s) { return [s.short, s.ff_expr, int(s.ff)]; });
    var wComb = 100 * a.comb_area / a.total_area;
    var h = '<h3>What the reports give for one PE</h3><div class="cols2"><div>' +
      '<div class="areabar" role="img" aria-label="Area of one PE: ' + pct(a.comb_area, a.total_area) + ' logic gates, ' + pct(a.seq_area, a.total_area) + ' flip-flops">' +
      '<span class="c" style="flex:' + wComb + '"></span><span class="s" style="flex:' + (100 - wComb) + '"></span></div>' +
      '<div class="legend"><span><span class="sw" style="background:color-mix(in srgb, var(--pe) 26%, var(--paper-3))"></span>logic gates ' + um2(a.comb_area) + ' (' + pct(a.comb_area, a.total_area) + ')</span>' +
      '<span><span class="sw" style="background:color-mix(in srgb, var(--m0) 55%, var(--paper-3))"></span>flip-flops ' + um2(a.seq_area) + ' (' + pct(a.seq_area, a.total_area) + ')</span></div>' +
      '<p class="cap">This bar is to scale: the area of one PE, ' + um2(a.total_area, 1) + ', split into the two kinds of cell the report separates.</p>' +
      table([
        ['Standard cells', int(a.cells)],
        ['&nbsp; logic gates', int(a.comb_cells)],
        ['&nbsp; of which buffers and inverters', int(a.bufinv_cells)],
        ['&nbsp; sequential cells (flip-flops)', int(a.seq_cells)],
        ['Wires (nets)', int(a.nets)]
      ], ['One PE', 'count']) + '</div><div>' +
      '<h4 style="margin-top:0">Flip-flops: what the design asks for, and what the tool built</h4>' +
      table(bitsRows.concat([['<b>Declared in the RTL</b>', '', '<b>' + int(pe.rtl_ff) + '</b>'], ['<b>Sequential cells after synthesis</b>', '', '<b>' + int(a.seq_cells) + '</b>']]), ['Register', 'how wide', 'flip-flops']) +
      '<p class="cap">The first rows are counted from the widths in the RTL (the design\'s source). The last row is from the area report. The difference is retiming: see "Product registers".</p></div></div>';
    $('#pesplit').innerHTML = h;
    pePanel();
  }
  function pePanel() {
    var s = D.pe.sections.filter(function (x) { return x.id === st.sec; })[0] || D.pe.sections[0];
    $$('#pesvg .blk').forEach(function (g) { g.classList.toggle('sel', g.getAttribute('data-sec') === s.id); });
    var h = '<p class="kicker">Section</p><h3>' + s.title + '</h3>';
    s.what.forEach(function (p) {
      if (p === 'TABLE') {
        var mt = D.pe.mult_table;
        h += '<div class="tscroll"><table class="ref"><thead><tr>' + mt[0].map(function (c) { return '<th>' + c + '</th>'; }).join('') + '</tr></thead><tbody>' +
          mt.slice(1).map(function (r) { return '<tr>' + r.map(function (c, i) { return i ? '<td>' + c + '</td>' : '<th scope="row">' + c.replace(/ x /g, ' × ') + '</th>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div>';
      } else h += '<p>' + p + '</p>';
    });
    h += s.why.map(function (p) { return '<p>' + p + '</p>'; }).join('');
    if (s.ff) h += '<p class="cap">Flip-flops declared here in the RTL: ' + s.ff_expr + ' = ' + int(s.ff) + ' bits.</p>';
    h += code(s.snippets);
    if (s.id === 'mult' || s.id === 'pipe' || s.id === 'acc') h += '<p><button id="zoompath">See the slowest path &#8594;</button></p>';
    $('#pepanel').innerHTML = h;
    var z = $('#zoompath');
    if (z) z.addEventListener('click', function () { location.hash = '#path'; });
  }

  /* ================================================================ 3 PATH */
  function drawPath() {
    var P = D.paths[st.path], svg = $('#pathsvg');
    var pick = $('#pathpick');
    if (D.paths.length > 1) {
      pick.innerHTML = '<label>Path: <select id="pathsel">' + D.paths.map(function (p, i) {
        return '<option value="' + i + '"' + (i === st.path ? ' selected' : '') + '>' + (i === 0 ? 'the worst path' : 'path ' + (i + 1)) + ': ' + ns(p.arrival) + ', slack ' + (p.slack >= 0 ? '+' : '') + ns(p.slack) +
          (p.n > 1 ? ' (the same in ' + p.n + ' PEs)' : '') + '</option>';
      }).join('') + '</select></label> <span class="cap">' + D.paths.length + ' different paths in the report\'s list of its worst ones.</span>';
      $('#pathsel').addEventListener('change', function (e) { st.path = +e.target.value; drawPath(); });
    } else pick.innerHTML = '';

    var W = 1000, x0 = 8, x1 = W - 8, total = Math.max(P.period, P.arrival + P.setup), k = (x1 - x0) / total;
    svg.textContent = '';
    svg.setAttribute('viewBox', '0 0 ' + W + ' 92');
    svg.setAttribute('aria-label', 'Delay of each cell on the path against the clock period of ' + ns(P.period, 2));
    var t = 0;
    P.gates.forEach(function (g, i) {
      var cls = 'seg ' + (g.role === 'gate' ? 'k' + (i % 2) : 'flop');
      var r = svgEl('rect', { 'class': cls, x: x0 + t * k, y: 26, width: Math.max(g.incr * k, 1), height: 30, 'data-i': i });
      r.appendChild(svgEl('title', {}, (i + 1) + '. ' + g.cell + ': +' + ps(g.incr) + ', arrives at ' + ns(g.at)));
      svg.appendChild(r);
      if (g.incr * k > 34) svg.appendChild(svgEl('text', { 'class': 't-xs', x: x0 + (t + g.incr / 2) * k, y: 45, 'text-anchor': 'middle', style: 'pointer-events:none;fill:var(--ink)' }, g.kind));
      t += g.incr;
    });
    var sx = x0 + P.arrival * k;
    var su = svgEl('rect', { 'class': 'seg setup', x: sx, y: 26, width: P.setup * k, height: 30 });
    su.appendChild(svgEl('title', {}, 'Setup time of the receiving flip-flop: ' + ps(P.setup)));
    svg.appendChild(su);
    if (P.slack >= 0) {
      var sl = svgEl('rect', { 'class': 'seg slack', x: sx + P.setup * k, y: 26, width: Math.max(P.slack * k, 1.5), height: 30 });
      sl.appendChild(svgEl('title', {}, 'Slack: ' + ps(P.slack) + ' to spare'));
      svg.appendChild(sl);
    } else {
      var v = svgEl('rect', { 'class': 'seg viol', x: x0 + P.period * k, y: 22, width: Math.max(-P.slack * k, 1.5), height: 38 });
      v.appendChild(svgEl('title', {}, 'Late by ' + ps(-P.slack)));
      svg.appendChild(v);
    }
    // axis
    var px = x0 + P.period * k;
    svg.appendChild(svgEl('path', { 'class': 'clk', d: 'M' + x0 + ' 62H' + (x0 + total * k) + 'M' + x0 + ' 18V66M' + px + ' 14V66' }));
    svg.appendChild(svgEl('text', { 'class': 't-sm', x: x0, y: 12 }, 'clock edge: 0'));
    svg.appendChild(svgEl('text', { 'class': 't-sm', x: px, y: 10, 'text-anchor': 'end' }, 'next clock edge: ' + ns(P.period, 2)));
    var stepT = total > 2 ? 0.5 : 0.2;
    for (var tt = stepT; tt < P.period - 0.05; tt += stepT) {
      svg.appendChild(svgEl('path', { 'class': 'clk', d: 'M' + (x0 + tt * k) + ' 62v5' }));
      svg.appendChild(svgEl('text', { 'class': 't-xs', x: x0 + tt * k, y: 79, 'text-anchor': 'middle' }, tt.toFixed(1)));
    }
    svg.appendChild(svgEl('text', { 'class': 't-xs', x: sx, y: 90, 'text-anchor': 'end' }, 'data arrives: ' + ns(P.arrival) + ' →'));
    $('#pathlegend').innerHTML =
      '<span><span class="sw" style="background:color-mix(in srgb, var(--m0) 70%, var(--paper-3))"></span>flip-flop (clock to output, and the wire into the last one)</span>' +
      '<span><span class="sw" style="background:color-mix(in srgb, var(--pe) 60%, var(--paper-3))"></span>logic gates, one segment each</span>' +
      '<span><span class="sw" style="background:color-mix(in srgb, var(--m1) 55%, var(--paper-3))"></span>setup time ' + ps(P.setup) + '</span>' +
      (P.slack >= 0 ? '<span><span class="sw" style="background:color-mix(in srgb, var(--ok) 55%, var(--paper-3))"></span>slack ' + ps(P.slack) + '</span>'
        : '<span><span class="sw" style="background:color-mix(in srgb, var(--warn) 70%, var(--paper-3))"></span>late by ' + ps(-P.slack) + '</span>');

    var ol = $('#gates');
    ol.innerHTML = P.gates.map(function (g, i) {
      var what = g.role === 'launch' ? 'starts here: clock to ' + g.pin : g.role === 'capture' ? 'ends here: pin ' + g.pin : 'output ' + g.pin + (g.edge === 'r' ? ' rises' : ' falls');
      return '<li class="' + (g.role === 'gate' ? '' : 'flop') + '"><button data-i="' + i + '"' + (g.known ? '' : ' disabled title="No drawing for this cell type"') + '>' +
        '<span class="gi">' + (i + 1) + ' of ' + P.gates.length + ' · ' + what + '</span>' +
        '<span class="gc">' + esc(g.cell) + '</span>' +
        '<span class="gd">+' + ps(g.incr) + ' <span class="muted">→ ' + ns(g.at, 3) + '</span></span>' +
        '<span class="gt">' + esc(g.inst) + '</span></button></li>';
    }).join('');
    $$('button', ol).forEach(function (b) {
      var i = +b.getAttribute('data-i');
      b.addEventListener('click', function () { st.from = { path: st.path, i: i }; location.hash = '#cell/' + P.gates[i].kind; });
      var hot = function (on) { var r = $('rect.seg[data-i="' + i + '"]', svg); if (r) r.classList.toggle('hot', on); };
      b.addEventListener('mouseenter', function () { hot(true); });
      b.addEventListener('mouseleave', function () { hot(false); });
      b.addEventListener('focus', function () { hot(true); });
      b.addEventListener('blur', function () { hot(false); });
    });
    $$('rect.seg[data-i]', svg).forEach(function (r) {
      var b = $('button[data-i="' + r.getAttribute('data-i') + '"]', ol);
      r.addEventListener('mouseenter', function () { b.classList.add('hot'); });
      r.addEventListener('mouseleave', function () { b.classList.remove('hot'); });
      r.addEventListener('click', function () { b.click(); });
    });

    // notes, all worked out from the path itself
    var kinds = {}, order = [], logic = P.gates.filter(function (g) { return g.role === 'gate'; });
    logic.forEach(function (g) { if (!kinds[g.kind]) { kinds[g.kind] = { n: 0, t: 0 }; order.push(g.kind); } kinds[g.kind].n++; kinds[g.kind].t += g.incr; });
    order.sort(function (a, b) { return kinds[b].t - kinds[a].t; });
    var slow = logic.slice().sort(function (a, b) { return b.incr - a.incr; })[0];
    var h = '<div class="note"><p><b>How to read it.</b> At time 0 the clock edge reaches the first flip-flop, <code>' + esc(P.start) + '</code>. ' + ps(P.gates[0].incr) +
      ' later its output has the new value (its <b>clock-to-output delay</b>). Each gate then adds its own delay, which includes the wire that feeds it. After ' + logic.length +
      ' gates the signal reaches the input of <code>' + esc(P.end) + '</code> at ' + ns(P.arrival) + '. That flip-flop needs its input steady ' + ps(P.setup) +
      ' before the next edge (its <b>setup time</b>), so the deadline is ' + ns(P.required) + '. ' +
      (P.met ? 'The signal makes it with ' + ps(P.slack) + ' to spare. That spare time is the <b>slack</b>.' : 'The signal is ' + ps(-P.slack) + ' late: <b>negative slack</b>.') +
      (P.n > 1 ? ' The report lists this same path ' + P.n + ' times, once per PE, because the PEs are identical copies.' : '') + '</p></div>';
    h += '<h3>Where the time goes</h3>' + table(order.map(function (kd) {
      return [esc(kd) + (D.cells[kd] ? '' : ' <span class="muted">(no drawing)</span>'), kinds[kd].n, ps(kinds[kd].t), pct(kinds[kd].t, P.arrival)];
    }).concat([['first flip-flop (clock to output)', 1, ps(P.gates[0].incr), pct(P.gates[0].incr, P.arrival)]]), ['Cell type', 'count', 'delay', 'share']);
    h += '<p class="cap">Sums of the report\'s per-cell increments; the share is of the ' + ns(P.arrival) + ' the signal takes to arrive (the last ' + ps(P.gates[P.gates.length - 1].incr) + ' is the wire into the final flip-flop). The slowest single gate is step ' + (P.gates.indexOf(slow) + 1) + ', ' + esc(slow.cell) + ', at ' + ps(slow.incr) +
      '. A name ending in X2 is the same gate with wider transistors than X1: it drives a heavier load faster and takes more area.</p>';
    var read = [];
    if (/mult/.test(P.start)) read.push('The first flip-flop\'s name starts with <code>' + esc(P.start.split('/')[0]) + '</code>: the tool made it inside a multiplier when it moved the product registers backwards (retiming, level 2).');
    if (kinds.FA) read.push('A run of ' + kinds.FA.n + ' full adders is what the middle of a multiplier looks like: it adds up many partial products by passing them through layers of full adders.');
    if (kinds.NOR2 || kinds.AOI21 || kinds.OAI21) read.push('The small NOR, NAND, AOI and OAI gates after them have the shape of a fast carry chain, the part of an adder that works out the carries.');
    var last = P.gates[P.gates.length - 1];
    if (last.kind === 'DFFR') read.push('The path ends at a flip-flop with a reset pin. In this design only the accumulator, the output register and the decode registers have a reset.');
    if (read.length) h += '<div class="note warn"><p><b>Our reading, not the report\'s.</b> The report only names cells and delays. ' + read.join(' ') + ' So this path most likely runs from the middle of a multiplier, through the rest of the multiply and the add, into the accumulator.</p></div>';
    if (D.pe.alone && st.path === 0) {
      var al = D.pe.alone;
      h += '<p class="cap">The PE was first synthesized by itself against a slightly shorter clock (' + ns(al.period, 2) + '), then frozen and placed ' + D.chip.pe.count +
        ' times. In that first report the same path has slack ' + (al.slack >= 0 ? '+' : '') + ns(al.slack) + (al.met ? '' : ' (late)') +
        '. The number that counts is the whole-chip one above, at ' + ns(P.period, 2) + '.</p>';
    }
    if (D.map && D.map.pe.path && st.path === 0 && D.map.pe.path.every(function (k) { return k >= 0; }))
      h = '<p><a href="#map/path"><b>See these ' + P.gates.length + ' cells on the whole-chip map &rarr;</b></a> <span class="cap">They are real instances in the netlist; the map marks them in PE 0.</span></p>' + h;
    $('#pathnotes').innerHTML = h;
  }

  /* ================================================================ 4 CELL */
  function cellNow() { return D.cells[st.cell]; }
  function drawCellPick() {
    var h = '<span class="lab">On the slowest path:</span>';
    D.cell_order.forEach(function (name, i) {
      if (i === D.on_path.length) h += '<span class="sep"></span><span class="lab">More cells:</span>';
      h += '<button data-cell="' + name + '" aria-pressed="' + (name === st.cell) + '">' + name + '</button>';
    });
    $('#cellpick').innerHTML = h;
    $$('#cellpick button').forEach(function (b) { b.addEventListener('click', function () { st.from = null; location.hash = '#cell/' + b.getAttribute('data-cell'); }); });
  }
  function drawCell() {
    var c = cellNow();
    st.state = c.init;
    drawCellPick();
    var uses = [];
    D.paths[0].gates.forEach(function (g, i) { if (g.kind === c.name) uses.push(i); });
    var areaTxt = Object.keys(c.areas).sort().map(function (k) { return k + ': ' + c.areas[k] + ' µm²'; }).join(', ');
    var h = '<h3 style="margin-bottom:2px">' + c.name + ' <span class="muted" style="font-weight:500">' + esc(c.title) + '</span></h3><p class="cap" style="margin-top:0">' +
      c.trans.length + ' transistors in this drawing' + (c.stages.length > 1 ? ', in ' + c.stages.length + ' stages' : ', one stage') + '. ' +
      (areaTxt ? 'Area of the library\'s real cell: ' + esc(areaTxt) + ' (from the library file, not the reports). ' : '') +
      (uses.length ? 'On the slowest path: ' + uses.map(function (i) {
        var g = D.paths[0].gates[i];
        return 'step ' + (i + 1) + ' (' + esc(g.cell) + ', +' + ps(g.incr) + ')';
      }).join(', ') + '. <button class="link" id="backpath">Back to the path</button>' : 'Not on the slowest path of this run.') + '</p>';
    $('#cellhead').innerHTML = h;
    var bp = $('#backpath');
    if (bp) bp.addEventListener('click', function () { location.hash = '#path'; });
    $('#v-sym').innerHTML = c.sym;
    $('#v-schem').innerHTML = c.schem;
    $('#v-stick').innerHTML = c.stick;
    var wide = +$('#v-schem svg').getAttribute('viewBox').split(' ')[2] > 400 || +$('#v-stick svg').getAttribute('viewBox').split(' ')[2] > 560;
    $('.three').classList.toggle('wide', wide);
    // small cells are drawn larger; wide ones keep their size and scroll sideways
    [['#v-sym', 400, 1.3, 1.3], ['#v-schem', 330, 1.3, 1.05], ['#v-stick', 300, 1.5, 1.15]].forEach(function (z) {
      var sv = $(z[0] + ' svg'), vb = sv.getAttribute('viewBox').split(' '), f = +vb[2] < z[1] ? z[2] : z[3];
      sv.setAttribute('width', +vb[2] * f);
      sv.setAttribute('height', +vb[3] * f);
    });
    // steps
    $('#steps').innerHTML = D.steps.map(function (s, i) { return '<button data-step="' + (i + 1) + '" title="' + esc(s[0]) + '">' + (i + 1) + '</button>'; }).join('');
    $$('#steps button').forEach(function (b) { b.addEventListener('click', function () { st.step = +b.getAttribute('data-step'); applyStep(); }); });
    // truth table
    var tt = $('#v-tt');
    if (!c.sequential) {
      var rows = c.states.map(function (s, i) { return i; }).sort(function (a, b) { return inBits(c, a) < inBits(c, b) ? -1 : 1; });
      tt.innerHTML = '<div class="ttwrap"><table class="tt"><thead><tr>' + c.inputs.map(function (n) { return '<th>' + n + '</th>'; }).join('') +
        c.outputs.map(function (n, i) { return '<th class="' + (i ? '' : 'o') + '">' + n + '</th>'; }).join('') + '</tr></thead><tbody>' +
        rows.map(function (i) {
          return '<tr data-s="' + i + '" tabindex="0">' + c.inputs.map(function (n) { return '<td>' + val(c, i, n) + '</td>'; }).join('') +
            c.outputs.map(function (n, k) { return '<td class="' + (k ? '' : 'o') + '"><b>' + val(c, i, n) + '</b></td>'; }).join('') + '</tr>';
        }).join('') + '</tbody></table></div><p class="cap">Every row was computed from the transistor network by the build script and compared with the cell\'s logic function. Click a row to set the inputs.</p>';
      $$('tr[data-s]', tt).forEach(function (r) {
        var go = function () { st.state = +r.getAttribute('data-s'); applyState(''); };
        r.addEventListener('click', go);
        r.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
      });
    } else {
      tt.innerHTML = '<table class="tt beh"><thead><tr><th>what happens</th><th class="o">Q</th></tr></thead><tbody style="cursor:default">' +
        '<tr><td>CK goes 0 → 1</td><td class="o">takes the value of D</td></tr><tr><td>anything else</td><td class="o">keeps its value</td></tr>' +
        (c.inputs.indexOf('RN') >= 0 ? '<tr><td>RN = 0</td><td class="o">0, at once</td></tr>' : '') +
        (c.inputs.indexOf('SN') >= 0 ? '<tr><td>SN = 0</td><td class="o">1, at once</td></tr>' : '') +
        (c.outputs.indexOf('QN') >= 0 ? '<tr><td>always</td><td class="o">QN is the opposite of Q</td></tr>' : '') + '</tbody></table>' +
        '<p class="cap">A flip-flop has memory, so it has no plain truth table. The build script tried every change of one input from every state the circuit can reach, and Q always did what this table says.</p>';
    }
    // toggles
    $('#toggles').innerHTML = c.inputs.map(function (n, i) { return '<button data-in="' + i + '"></button>'; }).join('') + '<span class="outs" id="outs"></span>';
    $$('#toggles button').forEach(function (b) {
      b.addEventListener('click', function () {
        var i = +b.getAttribute('data-in'), before = st.state;
        st.state = c.next[st.state][i];
        applyState(describe(c, before, st.state, c.inputs[i]));
      });
    });
    // cross-highlighting between the three views
    var root = $('#lv-cell');
    ['v-sym', 'v-schem', 'v-stick'].forEach(function (id) {
      var el = $('#' + id);
      el.onmouseover = function (e) {
        var t = e.target.closest ? e.target.closest('[data-t]') : null, n = e.target.getAttribute && e.target.getAttribute('data-net');
        $$('.hot', root).forEach(function (x) { x.classList.remove('hot'); });
        $$('.netlit', root).forEach(function (x) { x.classList.remove('netlit'); });
        if (t) $$('[data-t="' + t.getAttribute('data-t') + '"]', root).forEach(function (x) { x.classList.add('hot'); });
        else if (n) $$('[data-net="' + n + '"]', root).forEach(function (x) { x.classList.add('netlit'); });
      };
      el.onmouseleave = function () {
        $$('.hot', root).forEach(function (x) { x.classList.remove('hot'); });
        $$('.netlit', root).forEach(function (x) { x.classList.remove('netlit'); });
      };
    });
    explain(c);
    applyStep();
    applyState('');
  }
  function val(c, s, net) { var v = c.states[s].v[c.nets.indexOf(net)]; return v === 'z' ? '-' : v; }
  function inBits(c, s) { return c.inputs.map(function (n) { return val(c, s, n); }).join(''); }
  function describe(c, a, b, name) {
    if (!c.sequential) return '';
    var v = function (s, n) { return val(c, s, n); }, q = c.outputs[0], rn = c.inputs.indexOf('RN') >= 0, sn = c.inputs.indexOf('SN') >= 0;
    if (sn && v(b, 'SN') === '0') return name === 'SN' ? 'Set pulled low: Q is forced to 1 at once, without waiting for the clock.' : 'SN is 0, so Q stays 1 whatever D and CK do.';
    if (name === 'SN') return 'Set released. Q stays ' + v(b, q) + ' until the next rising clock edge.';
    if (rn && v(b, 'RN') === '0') return name === 'RN' ? 'Reset pulled low: Q is forced to 0 at once, without waiting for the clock.' : 'RN is 0, so Q stays 0 whatever D and CK do.';
    if (name === 'RN') return 'Reset released. Q stays ' + v(b, q) + ' until the next rising clock edge.';
    if (name === 'CK' && v(b, 'CK') === '1') return 'Rising clock edge: the master latch closes and holds D = ' + v(b, 'D') + ', the slave latch opens, so Q becomes ' + v(b, q) + '.';
    if (name === 'CK') return 'Falling clock edge: the slave latch closes and holds Q = ' + v(b, q) + '. The master opens again and follows D.';
    if (v(b, 'CK') === '0') return 'CK is 0: the master latch is open and node m follows D. The slave is closed, so Q does not move.';
    return 'CK is 1: the master latch is closed. D can change freely; nothing happens until the next rising edge.';
  }
  function applyStep() {
    var k = st.step;
    $$('#steps button').forEach(function (b) { b.setAttribute('aria-pressed', String(+b.getAttribute('data-step') === k)); });
    $('#stepcap').innerHTML = '<b>Step ' + k + ': ' + esc(D.steps[k - 1][0]) + '.</b> ' + esc(D.steps[k - 1][1]);
    $$('#v-stick [data-step]').forEach(function (e) {
      var s = +e.getAttribute('data-step'), u = e.getAttribute('data-until');
      e.style.display = (s <= k && (!u || k <= +u)) ? '' : 'none';
    });
  }
  function applyState(msg) {
    var c = cellNow(), s = c.states[st.state], root = $('#lv-cell');
    c.trans.forEach(function (t, i) {
      var on = s.on[i] === '1';
      $$('[data-t="' + t.name + '"]', root).forEach(function (e) { e.classList.toggle('on', on); });
    });
    c.nets.forEach(function (n, i) {
      $$('#v-schem [data-net="' + n + '"], #v-sym [data-net="' + n + '"]').forEach(function (e) { e.setAttribute('data-v', s.v[i]); });
    });
    $$('#toggles button').forEach(function (b) {
      var n = c.inputs[+b.getAttribute('data-in')], v = val(c, st.state, n);
      b.textContent = n + ' = ' + v;
      b.className = v === '1' ? 'one' : 'zero';
      b.setAttribute('aria-label', n + ' is ' + v + '. Press to flip it.');
    });
    $('#outs').innerHTML = c.outputs.map(function (n) { var v = val(c, st.state, n); return '<span class="outchip ' + (v === '1' ? 'one' : 'zero') + '">' + n + ' = ' + v + '</span>'; }).join('');
    $$('#v-tt tr[data-s]').forEach(function (r) { r.classList.toggle('cur', +r.getAttribute('data-s') === st.state); });
    var nOn = s.on.split('1').length - 1;
    $('#event').textContent = (msg ? msg + ' ' : '') + nOn + ' of ' + c.trans.length + ' transistors conduct.';
  }
  function rowText(parts) {
    return parts.map(function (p) { return p.charAt(0) === '[' ? '<b>' + esc(p) + '</b>' : p === '|' ? '&nbsp;&nbsp;‖&nbsp;&nbsp;' : esc(p); }).join(' ');
  }
  function explain(c) {
    var f = c.facts, h = '<h3>How it works</h3>';
    if (c.note) h += '<p>' + esc(c.note) + '</p>';
    else if (c.family_note) h += '<p>' + esc(c.family_note) + '</p>';
    h += '<h4>The transistor networks</h4><ol>';
    c.stages.forEach(function (s, i) {
      var lead = c.stages.length > 1 ? '<b>Stage ' + (i + 1) + ', ' + esc(s.caption) + '.</b> ' : '';
      if (s.kind === 'gate') {
        h += '<li>' + lead + 'The <b>pull-down network</b> (NMOS, between <code>' + esc(s.out) + '</code> and GND) conducts when <code>' + esc(s.down) +
          '</code> is true. The <b>pull-up network</b> (PMOS, between Vdd and <code>' + esc(s.out) + '</code>) conducts when <code>' + esc(s.up) + '</code> is true.</li>';
      } else {
        h += '<li>' + lead + 'A <b>transmission gate</b>: an NMOS (gate <code>' + esc(s.ng) + '</code>) and a PMOS (gate <code>' + esc(s.pg) + '</code>) side by side between <code>' +
          esc(s.a) + '</code> and <code>' + esc(s.b) + '</code>. Both conduct or neither does, so it is a switch that passes a 0 and a 1 equally well.</li>';
      }
    });
    h += '</ol><p class="cap">In these formulas · means "and" (transistors in series), + means "or" (transistors in parallel), and ! means "not" (a PMOS conducts when its gate is 0).</p>';
    if (!c.sequential && c.stages.length === 1) h += '<p>Exactly one of the two networks conducts for every input combination (the truth table above was computed that way), so the output is always driven and Vdd is never shorted to GND. That is the rule from Lecture 2.</p>';
    h += '<h4>The stick diagram</h4>';
    h += '<p>Both rows read left to right. A name in <b style="color:#D0122B">[brackets]</b> is a polysilicon gate; the names between are the nets on the pieces of diffusion. ' +
      'Where two transistors meet on the same net they share one piece of diffusion: that is the sharing step 3 asks for.</p>';
    h += '<p class="rowtxt">p row:&nbsp; ' + rowText(c.rows.p) + '</p><p class="rowtxt">n row:&nbsp; ' + rowText(c.rows.n) + '</p>';
    var br = f.breaks.p + f.breaks.n, tr = f.tracks;
    h += '<p>' + (br === 0 ? 'Each row is one unbroken strip: the build script found an order of the ' + f.gates + ' gate columns that walks through every transistor of both networks without lifting the pen (an <b>Euler path</b>).'
      : 'The order has ' + br + ' break' + (br > 1 ? 's' : '') + ' in the diffusion (shown as ‖ above): ' + f.breaks.p + ' in the p row, ' + f.breaks.n + ' in the n row. ' +
        (c.stages.length > 1 ? 'Breaks fall where neighbouring stages have no net in common.' : 'No order of these gates shares every source and drain.')) +
      ' It was found by trying the orders, not drawn by hand.</p>';
    h += '<p>' + f.contacts + ' contacts. ' + (c.wires.length ? 'Nets that touch more than one piece of diffusion get a blue metal wire: ' + c.wires.map(function (n) { return '<code>' + esc(n) + '</code>'; }).join(', ') + '. ' : '') +
      (tr.U || tr.L ? 'A wire that would cross another in the middle runs on the far side of its row instead, where no power contact is in its way. ' : '') +
      'All metal is on one layer, and no two wires of that layer cross.</p>';
    if (c.stages.length > 1) h += '<p>A signal that feeds several gates (an input used in two stages, or one stage\'s output driving the next) is shown by the same name on each polysilicon line, not by a drawn wire. Hover over a name to light up everything on that signal.</p>';
    h += '<p class="cap">Checked when the page was built: the finished drawing was read back (a transistor wherever polysilicon crosses diffusion, a connection wherever same-layer sticks touch or a contact joins two layers) and it gave exactly the ' +
      f.transistors + ' transistors of the schematic, connected the same way.</p>';
    $('#explain').innerHTML = h;
  }

  /* ================================================================ routing */
  var drawn = {};
  function show() {
    var parts = (location.hash || '#' + HOME).slice(1).split('/'), lv = LEVELS.indexOf(parts[0]) >= 0 || (parts[0] === 'map' && D.map) ? parts[0] : HOME;
    if (lv === 'cell' && parts[1] && D.cells[parts[1]]) { if (st.cell !== parts[1]) drawn.cell = false; st.cell = parts[1]; }
    if (lv === 'pe' && parts[1]) st.sec = parts[1];
    LEVELS.concat(['map']).forEach(function (l) { $('#lv-' + l).hidden = l !== lv; });
    $$('nav.crumbs a').forEach(function (a) {
      if (a.getAttribute('data-level') === lv) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    if (lv === 'map') window.ChipMap.show(parts[1]);
    else if (!drawn[lv]) {
      ({ chip: drawChip, pe: drawPE, path: drawPath, cell: drawCell })[lv]();
      drawn[lv] = true;
    } else if (lv === 'pe') pePanel();
    document.title = 'Chip explorer: ' + ({ map: 'whole-chip map', chip: 'chip', pe: 'processing element', path: 'slowest path', cell: st.cell })[lv];
  }
  window.addEventListener('hashchange', function () { show(); window.scrollTo(0, 0); });
  document.addEventListener('keydown', function (e) {
    if ((e.target && e.target.closest && e.target.closest('select, input, textarea')) || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.target === $('#mapcv') && e.key !== 'Escape') return;
    var cur = LEVELS.indexOf((location.hash || '#' + HOME).slice(1).split('/')[0]);
    if (e.key >= '1' && e.key <= '4') location.hash = '#' + LEVELS[+e.key - 1];
    else if (e.key === '0' && D.map) location.hash = '#map';
    else if (e.key === 'Escape' && cur > 0) location.hash = '#' + LEVELS[cur - 1];
    else if (e.key === 'Escape' && cur === 0 && D.map) location.hash = '#map';
  });

  var k = D.checks;
  $('#checks').innerHTML =
    '<li><b>Transistor networks.</b> ' + k.cells + ' cells, each written once as a transistor netlist. For every input combination (for the flip-flops: every reachable state and every change of one input) the network was evaluated switch by switch and compared with the cell\'s logic function: ' + k.cases + ' settled states in all, no mismatch.</li>' +
    '<li><b>The checks can fail.</b> ' + k.negative + ' deliberately broken cells and drawings were fed to the same checks, and all were rejected.</li>' +
    '<li><b>Stick diagrams.</b> Each one is a valid shared-diffusion order in both rows, and reading the finished drawing back gives the schematic\'s netlist.</li>' +
    (k.liberty ? '<li><b>Library.</b> ' + k.liberty + ' cell outputs were compared with the function strings recorded from the open NanGate library file' + (D.lib_source ? ' (' + esc(D.lib_source) + ')' : '') + '. They agree.</li>' : '') +
    '<li><b>Numbers.</b> Read from the reports of run <code>' + esc(D.chip.run) + '</code>; the build stops if a report is missing, if the per-block areas do not add up to the total, or if the path\'s delays do not add up to its arrival time.</li>' +
    (D.map ? '<li><b>Whole-chip map.</b> ' + (D.map.source === 'dc'
      ? 'The netlist was read from the file the synthesis tool wrote and compared with the reports: cell count and flip-flop count of a PE, cell count of the chip' + (D.map.has_areas ? ', and the sum of the library areas of all its cells against the reported cell area' : '') +
        '. All equal. The ' + D.paths[0].gates.length + ' cells of the reported slowest path exist in it under the same names and types.' +
        (D.map.equiv ? ' One PE of it was also simulated for ' + D.map.equiv.cycles + ' clock cycles with random inputs, next to a second netlist made from the same design source by another tool (Yosys): all ' + int(D.map.equiv.bits) + ' output bits agreed, and a deliberately wrong cell function was noticed.' : '')
      : D.map.yosys.checked + ' gate types of the map\'s netlist were compared with the synthesis tool\'s own definition of each gate, and every cell of that netlist is one of them.') +
      ' Each map tile was read back and compared with its transistor netlist like the drawings on level 4.</li>' : '') +
    '<li>Keyboard: Tab moves through the levels, blocks and gates; Enter opens one; keys 1 to 4 jump to a level' + (D.map ? ', 0 to the map' : '') + '; Esc goes up one level. On the map: arrow keys move, + and - zoom, F fits the chip.</li>';
  if (!D.map) { $('#mapnav').hidden = true; $('#mapfoot').hidden = true; }
  else {
    var mp = D.map, npe = mp.glue.insts.length, dc = mp.source === 'dc', nm = D.chip.mems.length;
    $('#maplede').innerHTML = (dc ? 'Every gate of the synthesized chip' : 'Every gate of the chip') + ', each drawn as its stick diagram, on one sheet: <b>' + int(mp.total_cells) + ' cells, ' +
      (mp.total_transistors / 1e6).toFixed(2) + ' million transistors as drawn</b>. Drag to move, scroll or pinch to zoom, click a cell. Zoom far enough and the coloured tiles turn into rails, diffusion, polysilicon and metal.';
    var h = '<div class="note ' + (dc ? 'ok' : 'warn') + '"><p><b>What is real here, and what is ours.</b></p>';
    if (dc) {
      var lab = { pe_cells: 'Cells in one PE', pe_ff: 'Flip-flops in one PE', bufinv_cells: 'Buffers and inverters on the chip', leaf_cells: 'Cells on the chip (with the ' + nm + ' memory black boxes)', seq_cells: 'Flip-flops on the chip', n_pe: 'PEs',
        pe_area: 'Cell area of one PE, µm²', total_area: 'Cell area of the chip, µm²', path_cells: 'Cells of the slowest path found by name' };
      h += '<p><b>Real: the gates and the wiring between them.</b> This is the netlist the synthesis tool (Design Compiler) wrote for this run, the same one the area, power and timing numbers on levels 1 to 3 describe. ' +
        'Every instance name is the tool\'s own (<code>' + esc(D.paths[0].gates[1].inst) + '</code>, <code>' + esc(D.paths[0].start) + '</code>). The build compared it with the reports:</p>' +
        '<div class="tscroll"><table class="ref xck"><thead><tr><th>Check</th><th class="num">reports</th><th class="num">netlist</th><th></th></tr></thead><tbody>' +
        mp.checks.map(function (c) {
          var f = function (v) { return typeof v === 'number' && v % 1 ? v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : int(v); };
          return '<tr><th scope="row">' + lab[c.what] + '</th><td class="num">' + f(c.expected) + '</td><td class="num">' + f(c.found) + '</td><td class="ok">equal</td></tr>';
        }).join('') + '</tbody></table></div>' +
        (mp.has_areas ? '<p class="cap">The areas are the sum, over every cell in the netlist, of that cell\'s area in the library. The map draws ' + int(mp.total_cells) + ' cells: the chip\'s ' + int(D.chip.qor.leaf_cells) + ' minus the ' + nm + ' memories, which are empty boxes.</p>' : '') +
        (mp.equiv ? '<p><b>Read correctly?</b> One PE of this netlist was simulated for ' + mp.equiv.cycles + ' clock cycles with random inputs, using the cell functions of level 4, next to a second netlist that an independent tool (Yosys ' + esc(mp.yosys.version) +
          ') made from the same design source. Their outputs agreed on all ' + int(mp.equiv.bits) + ' bits. That is a test, not a proof, but a single misread pin or cell function shows up in it at once.</p>' : '') +
        '<p><b>Ours: where things are.</b> Synthesis does not place cells, and this project never runs place and route, so the chip has no real layout. Positions on this map are the explorer\'s own arrangement: ' +
        'in each block the flip-flops come first, then the gates in order of logic depth (how many gates a signal has passed through since a flip-flop). All ' + npe + ' PEs are one netlist: the tool built the PE once and used it ' + npe + ' times.</p>' +
        '<p><b>Ours: the inside of each tile.</b> A tile is the textbook stick diagram of the cell\'s logic function from level 4, not the library\'s mask layout. <b>Drive strength is a label only</b>: an X2 or X4 cell (wider transistors) is drawn exactly like the X1; the name under the tile says which it is. ' +
        'That is why the transistor count says "as drawn": one transistor per switch.</p>' +
        '<p><b>Wires between cells are real connections, not drawn wires.</b> With no layout there is nowhere true to route them. Click a cell: green lines come from the cells that feed it, orange lines go to the cells it drives, and the panel names the nets.</p>' +
        '<p><b>What can be found by name.</b> Retiming gave every one of the ' + int(mp.dc_pe_ff) + ' flip-flops in a PE a tool-made name (<code>clk_r_REG…</code>), so registers such as <code>acc</code> cannot be looked up there. ' +
        'The "Find" list offers what the netlist still names: the few hundred cells that carry a datapath name from the tool (<code>mult_x_…</code> is one multiplier operator, <code>DP_OP_…</code> a group of arithmetic the tool merged), the flip-flops that drive the output port directly, ' +
        'and the registers of the controller and buffer logic, which kept their names. Any instance can be found by typing its name, for example one from the timing report.</p>';
    } else {
      var y = mp.yosys;
      h += '<p><b>The gates are a real netlist of this design, but not the one the reports describe.</b> The run folder has no <code>netlist/top.mapped.v</code>, so the same design source was synthesized again with the open-source tool Yosys ' + esc(y.version) +
        ', onto twelve simple gate types: ' + int(y.pe_cells) + ' cells per PE (Design Compiler: ' + int(mp.dc_pe_cells) + ', with ' + int(mp.dc_pe_ff) + ' flip-flops after retiming). Both are correct circuits for the same design. They are not the same circuit. ' +
        (y.pe_ff === mp.rtl_ff ? 'A PE here has exactly ' + y.pe_ff + ' flip-flops, the number the design source declares.' : '') + '</p>' +
        '<p><b>The arrangement is ours.</b> Synthesis does not place cells. In each block the flip-flops come first, then the gates in order of logic depth. All ' + npe + ' PEs are the same netlist drawn ' + npe + ' times.</p>' +
        '<p><b>Wires between cells are not drawn.</b> Click a cell: green lines come from the cells that feed it, orange lines go to the cells it drives. The memories are black boxes.</p>';
    }
    $('#mapnote').innerHTML = h + '</div>';
    $('#mapfoot').innerHTML = dc ? '<b>The whole-chip map shows the real netlist, in an arrangement of our own.</b> Its gates and connections are the synthesized netlist behind the reported numbers. Where a cell sits on the map means nothing: the design was never placed and routed.'
      : '<b>The whole-chip map is a second synthesis.</b> Its gates come from an open-source tool run on the same design source, not from the netlist behind the reported numbers, and its arrangement is ours.';
  }

  var tb = $('#themebtn'), root = document.documentElement;
  function getTheme() { try { return localStorage.getItem('chipx-theme'); } catch (e) { return null; } }
  var saved = getTheme();
  if (saved === 'light' || saved === 'dark') root.setAttribute('data-theme', saved);
  tb.addEventListener('click', function () {
    var dark = root.getAttribute('data-theme') ? root.getAttribute('data-theme') === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
    var next = dark ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem('chipx-theme', next); } catch (e) { /* private mode: the choice lasts for this visit only */ }
  });
  show();
})();
