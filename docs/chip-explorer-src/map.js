/* The whole-chip map: every gate of a real gate-level netlist of the design, each drawn as its
   checked stick diagram, on one canvas you can pan and zoom from the whole chip to one transistor.
   Data: window.CHIP.map, built by netlist.py (the netlist) and sticks.py (the tiles).
   Far out, a block is a picture of its cells as coloured tiles; closer, the tiles themselves;
   closer still, the sticks. Nothing is drawn that is not in the netlist. */
(function () {
  'use strict';
  var D = window.CHIP, M = D.map;
  if (!M) return;
  var $ = function (s) { return document.querySelector(s); };
  var H = M.H, GAP = 30, PITCH = H + GAP;
  var FAM = [['flip-flops', /^DFF/, '#F0A030'], ['adders (FA, HA)', /^(FA|HA)$/, '#E0533D'], ['XOR, XNOR', /^XN?OR/, '#9A5BD0'], ['multiplexers', /^MUX/, '#DB5A8E'],
    ['AND-OR-INVERT', /^AOI/, '#2FA89B'], ['OR-AND-INVERT', /^OAI/, '#7BB342'], ['NAND, AND', /^N?AND/, '#6C9BE0'], ['NOR, OR', /^N?OR/, '#3E6DB5'], ['inverters, buffers', /^(INV|BUF|CLKBUF)$/, '#98A2AE']];
  function fam(cell) { for (var i = 0; i < FAM.length; i++) if (FAM[i][1].test(cell)) return i; return FAM.length - 1; }
  var LAYER = [['#FF00E6', 4], ['#E8900C', 5], ['#12A812', 5], ['#F0142D', 4], ['#2540E8', 3.4]];
  var T = M.types.map(function (t) {
    var tile = M.tiles[t.cell], f = fam(t.cell);
    return { label: t.label, cell: t.cell, w: tile.w, tile: tile, nin: t.ins.length, arity: t.ins.length + t.outs.length, ins: t.ins, outs: t.outs,
      ff: /^DFF/.test(t.cell), fam: f, color: /^DFF[RS]/.test(t.cell) ? '#C46A00' : FAM[f][2] };
  });

  function layout(b, label) {
    var n = b.t.length, types = new Uint8Array(n), x = new Float32Array(n), row = new Int32Array(n), i0 = new Int32Array(n + 1);
    var rowW = Math.sqrt(b.width * PITCH) * 1.02, cx = 0, r = 0, starts = [0], maxW = 0;
    for (var k = 0; k < n; k++) {
      var ti = b.t[k], w = T[ti].w;
      if ((cx + w > rowW && cx > 0) || (k === b.n_ff && cx > 0)) { r++; starts.push(k); cx = 0; }
      types[k] = ti; x[k] = cx; row[k] = r; cx += w; if (cx > maxW) maxW = cx;
      i0[k + 1] = i0[k] + T[ti].arity;
    }
    starts.push(n);
    return { b: b, n: n, types: types, x: x, row: row, starts: starts, i0: i0, w: maxW, h: (r + 1) * PITCH - GAP, label: label, thumb: null, drv: null, loads: null };
  }
  var PE = layout(M.pe, 'PE'), GL = layout(M.glue, 'controller + buffer logic');
  var nPE = M.glue.insts.length, cols = Math.ceil(Math.sqrt(nPE)), gap = PE.w * 0.045;
  var leftW = Math.max(GL.w, PE.w * 0.42), gx = leftW + gap * 2.2;
  var insts = [{ blk: GL, x: 0, y: 0, name: 'Controller, buffer logic, program counter', pe: -1 }];
  for (var i = 0; i < nPE; i++) insts.push({ blk: PE, x: gx + (i % cols) * (PE.w + gap), y: Math.floor(i / cols) * (PE.h + gap), name: 'PE ' + i, pe: i });
  var memH = PE.h * 0.26, mems = D.chip.mems.slice().sort(function (a, b) { return a.tag < b.tag ? -1 : 1; }).map(function (m, k) {
    return { m: m, x: 0, y: GL.h + gap * 2 + k * (memH + gap), w: leftW, h: memH };
  });
  var world = { w: gx + cols * (PE.w + gap) - gap, h: Math.max(Math.ceil(nPE / cols) * (PE.h + gap) - gap, mems.length ? mems[mems.length - 1].y + memH : 0) };

  var cv = $('#mapcv'), ctx = cv.getContext('2d'), view = { s: 1, tx: 0, ty: 0 }, cw = 0, ch = 0, dpr = 1, sel = null, hl = null, showPath = false, pending = false;
  var S_THUMB = 0.05, S_STICK = 0.16;

  function thumb(blk) {
    if (blk.thumb) return blk.thumb;
    var c = document.createElement('canvas'), sc = Math.min(1200 / blk.w, 1);
    c.width = Math.ceil(blk.w * sc); c.height = Math.ceil(blk.h * sc);
    var g = c.getContext('2d');
    g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
    for (var k = 0; k < blk.n; k++) {
      var t = T[blk.types[k]];
      g.fillStyle = t.color;
      g.fillRect(blk.x[k] * sc, blk.row[k] * PITCH * sc, Math.max(t.w * sc - 0.6, 0.6), Math.max(H * sc - 1, 1));
    }
    blk.thumb = c; blk.tsc = sc;
    return c;
  }
  function nets(blk) {
    if (blk.drv) return;
    var b = blk.b, drv = new Int32Array(b.n_nets).fill(-1), cnt = new Int32Array(b.n_nets + 1), k, j, n;
    for (k = 0; k < blk.n; k++) for (j = blk.i0[k] + T[blk.types[k]].nin; j < blk.i0[k + 1]; j++) if (b.c[j] >= 0) drv[b.c[j]] = k;
    for (k = 0; k < blk.n; k++) for (j = blk.i0[k]; j < blk.i0[k] + T[blk.types[k]].nin; j++) if (b.c[j] >= 0) cnt[b.c[j] + 1]++;
    for (j = 0; j < b.n_nets; j++) cnt[j + 1] += cnt[j];
    var fill = cnt.slice(0, b.n_nets), list = new Int32Array(cnt[b.n_nets]);
    for (k = 0; k < blk.n; k++) for (j = blk.i0[k]; j < blk.i0[k] + T[blk.types[k]].nin; j++) { n = b.c[j]; if (n >= 0) list[fill[n]++] = k; }
    blk.drv = drv; blk.loadStart = cnt; blk.loads = list;
  }
  function firstInRow(blk, r, wx) {      // first cell of row r whose right edge is past wx
    var a = blk.starts[r], e = blk.starts[r + 1];
    while (a < e) { var m = (a + e) >> 1; if (blk.x[m] + T[blk.types[m]].w <= wx) a = m + 1; else e = m; }
    return a;
  }
  function centre(inst, k) { var b = inst.blk; return [inst.x + b.x[k] + T[b.types[k]].w / 2, inst.y + b.row[k] * PITCH + H / 2]; }

  function resize() {
    var r = cv.getBoundingClientRect();
    if (!r.width) return;
    dpr = window.devicePixelRatio || 1; cw = r.width; ch = r.height;
    cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr);
    request();
  }
  function fit(x, y, w, h, pad) {
    pad = pad == null ? 0.06 : pad;
    var s = Math.min(cw / (w * (1 + 2 * pad)), ch / (h * (1 + 2 * pad)));
    view.s = Math.min(s, 2.5); view.tx = cw / 2 - (x + w / 2) * view.s; view.ty = ch / 2 - (y + h / 2) * view.s;
    request();
  }
  function fitAll() { fit(0, 0, world.w, world.h, 0.03); }
  function zoomAt(f, px, py) {
    var min = Math.min(cw / world.w, ch / world.h) * 0.6, s = Math.max(min, Math.min(3, view.s * f));
    f = s / view.s;
    view.tx = px - (px - view.tx) * f; view.ty = py - (py - view.ty) * f; view.s = s;
    request();
  }
  function request() { if (!pending) { pending = true; requestAnimationFrame(draw); } }

  function draw() {
    pending = false;
    if (!cw) return;
    var s = view.s, tx = view.tx, ty = view.ty, vis = [], nTiles = 0;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = '#FFFFFF'; ctx.fillRect(0, 0, cw, ch);
    var wl = -tx / s, wt = -ty / s, wr = (cw - tx) / s, wb = (ch - ty) / s, mode = s < S_THUMB ? 0 : s < S_STICK ? 1 : 2;
    insts.forEach(function (inst) {
      var b = inst.blk;
      if (inst.x > wr || inst.x + b.w < wl || inst.y > wb || inst.y + b.h < wt) return;
      if (mode === 0) {
        ctx.drawImage(thumb(b), inst.x * s + tx, inst.y * s + ty, b.w * s, b.h * s);
        return;
      }
      var r0 = Math.max(0, Math.floor((wt - inst.y) / PITCH)), r1 = Math.min(b.starts.length - 2, Math.floor((wb - inst.y) / PITCH));
      for (var r = r0; r <= r1; r++) {
        var e = b.starts[r + 1], wy = inst.y + r * PITCH;
        for (var k = firstInRow(b, r, wl - inst.x); k < e && inst.x + b.x[k] < wr; k++) {
          var t = T[b.types[k]], wx = inst.x + b.x[k];
          if (mode === 1) { ctx.fillStyle = t.color; ctx.fillRect(wx * s + tx, wy * s + ty, Math.max(t.w * s - 0.7, 0.7), Math.max(H * s - 0.7, 0.7)); nTiles++; }
          else vis.push(t, wx, wy, k, inst);
        }
      }
    });
    if (mode === 2) {
      nTiles = vis.length / 5;
      var j, q, sg;
      ctx.lineCap = 'butt';
      for (var L = 0; L < 5; L++) {
        ctx.beginPath();
        for (j = 0; j < vis.length; j += 5) {
          sg = vis[j].tile.segs[L];
          var ox = vis[j + 1] * s + tx, oy = vis[j + 2] * s + ty;
          for (q = 0; q < sg.length; q += 4) { ctx.moveTo(ox + sg[q] * s, oy + sg[q + 1] * s); ctx.lineTo(ox + sg[q + 2] * s, oy + sg[q + 3] * s); }
        }
        ctx.strokeStyle = LAYER[L][0]; ctx.lineWidth = Math.max(LAYER[L][1] * s, 0.7); ctx.stroke();
      }
      if (s > 0.36) {
        ctx.beginPath();
        for (j = 0; j < vis.length; j += 5) {
          sg = vis[j].tile.ct;
          for (q = 0; q < sg.length; q += 2) {
            var px = (vis[j + 1] + sg[q]) * s + tx, py = (vis[j + 2] + sg[q + 1]) * s + ty;
            ctx.moveTo(px + 3.6 * s, py); ctx.arc(px, py, 3.6 * s, 0, 6.2832);
          }
        }
        ctx.fillStyle = '#000'; ctx.fill();
      }
      if (s > 0.42) {                                   // what each tile is, written in the gap under its row
        ctx.fillStyle = '#333'; ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
        ctx.font = '600 ' + Math.min(12 * s, 15) + 'px ui-monospace, Menlo, monospace';
        for (j = 0; j < vis.length; j += 5) {
          var bb = vis[j + 4].blk.b, nm = bb.names ? bb.names[vis[j + 3]] : (vis[j].ff ? bb.nets[bb.c[vis[j + 4].blk.i0[vis[j + 3]] + vis[j].nin]] : '');
          ctx.fillText(vis[j].label + (nm ? '  ' + nm : ''), (vis[j + 1] + 6) * s + tx, (vis[j + 2] + H + 14) * s + ty, (vis[j].w - 8) * s);
        }
      }
      if (s > 0.85) {                                   // the names inside a tile
        ctx.font = (10 * s) + 'px system-ui, sans-serif'; ctx.lineWidth = 0.8;
        for (j = 0; j < vis.length; j += 5) {
          var tl = vis[j].tile, bx = vis[j + 1], by = vis[j + 2];
          ctx.fillStyle = '#fff'; ctx.strokeStyle = '#2540E8';
          for (q = 0; q < tl.tags.length; q++) {
            var g = tl.tags[q];
            ctx.fillRect((bx + g[0]) * s + tx, (by + g[1]) * s + ty, g[2] * s, g[3] * s);
            ctx.strokeRect((bx + g[0]) * s + tx, (by + g[1]) * s + ty, g[2] * s, g[3] * s);
          }
          for (q = 0; q < tl.lb.length; q++) {
            var lb = tl.lb[q];
            ctx.fillStyle = lb[4] === 'node' ? '#666' : '#111';
            ctx.textAlign = lb[3] === 'm' ? 'center' : lb[3] === 'e' ? 'right' : 'left';
            ctx.fillText(lb[0], (bx + lb[1]) * s + tx, (by + lb[2]) * s + ty);
          }
        }
      }
    }
    // block frames and names
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    insts.forEach(function (inst) {
      var b = inst.blk, x = inst.x * s + tx, y = inst.y * s + ty, w = b.w * s, h = b.h * s;
      if (x > cw || y > ch || x + w < 0 || y + h < 0) return;
      ctx.strokeStyle = '#222'; ctx.lineWidth = 1; ctx.setLineDash([]); ctx.strokeRect(x - 2, y - 2, w + 4, h + 4);
      if (mode === 0 && w > 44) {
        var txt = inst.pe < 0 ? (w > 150 ? 'controller + buffer logic' : 'ctl') : inst.name, fs = Math.max(10, Math.min(w / 7, 30, 1.5 * w / txt.length));
        ctx.font = '700 ' + fs + 'px system-ui, sans-serif';
        var mw = ctx.measureText(txt).width + 14;
        ctx.fillStyle = 'rgba(255,255,255,.86)'; ctx.fillRect(x + w / 2 - mw / 2, y + h / 2 - fs * 0.75, mw, fs * 1.5);
        ctx.fillStyle = '#111'; ctx.fillText(txt, x + w / 2, y + h / 2 + 1);
      }
    });
    mems.forEach(function (m) {
      var x = m.x * s + tx, y = m.y * s + ty, w = m.w * s, h = m.h * s;
      if (x > cw || y > ch || x + w < 0 || y + h < 0) return;
      ctx.strokeStyle = '#555'; ctx.lineWidth = 1.2; ctx.setLineDash([6, 4]); ctx.strokeRect(x, y, w, h); ctx.setLineDash([]);
      var fs = Math.min(1.6 * w / Math.max(m.m.role.length, 9), h / 4, 20);
      if (fs >= 6.5) {
        ctx.fillStyle = '#333'; ctx.font = '700 ' + fs + 'px system-ui, sans-serif'; ctx.fillText(m.m.tag, x + w / 2, y + h / 2 - fs * 1.1);
        ctx.font = fs * 0.85 + 'px system-ui, sans-serif'; ctx.fillText(m.m.role, x + w / 2, y + h / 2);
        ctx.fillText('black box', x + w / 2, y + h / 2 + fs * 1.05);
      }
    });
    if (hl) hl.ks.forEach(function (k) { mark(hl.inst, k, '#D0006F', 2); });
    if (showPath && M.pe.path) drawPath();
    if (sel) drawSel();
    var total = M.total_cells;
    $('#maphud').textContent = (mode === 0 ? 'Zoomed out: each block is a picture of its cells, one coloured tile per cell.'
      : mode === 1 ? 'About ' + nTiles.toLocaleString('en-US') + ' cells in view, one coloured tile each. Zoom in further for the sticks.'
        : nTiles.toLocaleString('en-US') + ' cells in view as stick diagrams' + (s > 0.85 ? ', with their net names.' : '. Zoom in further for the names.')) +
      ' The whole map holds ' + total.toLocaleString('en-US') + ' cells.';
  }
  function drawSel() {
    var inst = sel.inst, b = inst.blk, k = sel.k, s = view.s, tx = view.tx, ty = view.ty, t = T[b.types[k]], j, q;
    nets(b);
    var c0 = centre(inst, k);
    ctx.lineWidth = 1.6;
    for (j = b.i0[k]; j < b.i0[k] + t.nin; j++) {
      var n = b.b.c[j], d = n >= 0 ? b.drv[n] : -1;
      if (d < 0) continue;
      var c1 = centre(inst, d);
      ctx.strokeStyle = 'rgba(0,150,90,.9)'; ctx.beginPath(); ctx.moveTo(c1[0] * s + tx, c1[1] * s + ty); ctx.lineTo(c0[0] * s + tx, c0[1] * s + ty); ctx.stroke();
      mark(inst, d, 'rgba(0,150,90,.95)');
    }
    for (j = b.i0[k] + t.nin; j < b.i0[k + 1]; j++) {
      var o = b.b.c[j];
      if (o < 0) continue;
      var a = b.loadStart[o], e = Math.min(b.loadStart[o + 1], a + 80);
      for (q = a; q < e; q++) {
        var c2 = centre(inst, b.loads[q]);
        ctx.strokeStyle = 'rgba(220,90,0,.85)'; ctx.beginPath(); ctx.moveTo(c0[0] * s + tx, c0[1] * s + ty); ctx.lineTo(c2[0] * s + tx, c2[1] * s + ty); ctx.stroke();
        mark(inst, b.loads[q], 'rgba(220,90,0,.95)');
      }
    }
    mark(inst, k, '#000', 3);
  }
  function drawPath() {
    var inst = insts[1], p = M.pe.path, s = view.s, tx = view.tx, ty = view.ty, i, c;
    ctx.strokeStyle = '#D0006F'; ctx.lineWidth = 2.4; ctx.beginPath();
    for (i = 0; i < p.length; i++) { c = centre(inst, p[i]); if (i) ctx.lineTo(c[0] * s + tx, c[1] * s + ty); else ctx.moveTo(c[0] * s + tx, c[1] * s + ty); }
    ctx.stroke();
    ctx.font = '700 11px system-ui, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (i = 0; i < p.length; i++) {
      c = centre(inst, p[i]);
      ctx.fillStyle = '#D0006F'; ctx.beginPath(); ctx.arc(c[0] * s + tx, c[1] * s + ty, 9, 0, 6.2832); ctx.fill();
      ctx.fillStyle = '#fff'; ctx.fillText(i + 1, c[0] * s + tx, c[1] * s + ty + 0.5);
    }
  }
  function mark(inst, k, col, lw) {
    var b = inst.blk, s = view.s, w = Math.max(T[b.types[k]].w * s, 4), h = Math.max(H * s, 4);
    ctx.strokeStyle = col; ctx.lineWidth = lw || 2;
    ctx.strokeRect((inst.x + b.x[k]) * s + view.tx - (w - T[b.types[k]].w * s) / 2, (inst.y + b.row[k] * PITCH) * s + view.ty - (h - H * s) / 2, w, h);
  }

  /* ---------------------------------------------------------------- picking and the side panel */
  function pick(px, py) {
    var wx = (px - view.tx) / view.s, wy = (py - view.ty) / view.s;
    for (var q = 0; q < insts.length; q++) {
      var inst = insts[q], b = inst.blk;
      if (wx < inst.x || wy < inst.y || wx > inst.x + b.w || wy > inst.y + b.h) continue;
      var r = Math.floor((wy - inst.y) / PITCH);
      if (r > b.starts.length - 2 || (wy - inst.y) - r * PITCH > H) return { inst: inst, k: -1 };
      var k = firstInRow(b, r, wx - inst.x);
      return { inst: inst, k: k < b.starts[r + 1] && b.x[k] <= wx - inst.x ? k : -1 };
    }
    return null;
  }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
  function cellName(b, k) { var t = T[b.types[k]]; return b.b.names ? b.b.names[k] + ' (' + t.label + ')' : t.label + ' #' + k; }
  function netName(b, n) { return n === -1 ? 'constant 0' : n === -2 ? 'constant 1' : n < 0 ? 'not connected' : (b.b.nets[n] || 'an unnamed net'); }
  function panel() {
    var p = $('#mappanel');
    if (!sel) {
      p.innerHTML = '<p class="kicker">Nothing selected</p><p>Zoom in and click a cell. You will see what it is, which cells feed it (green lines) and which cells it drives (orange lines).</p>';
      return;
    }
    var inst = sel.inst, b = inst.blk, k = sel.k, t = T[b.types[k]], h, j, q;
    nets(b);
    h = '<p class="kicker">' + esc(inst.name) + (b.b.names ? ', instance ' + esc(b.b.names[k]) : ', cell ' + (k + 1) + ' of ' + b.n) + '</p><h3>' + esc(t.label) + ' <span class="muted" style="font-weight:500">' +
      esc(D.cells[t.cell].title) + ', ' + D.cells[t.cell].trans.length + ' transistors as drawn</span></h3><ul class="maplist">';
    for (j = 0; j < t.nin; j++) {
      var n = b.b.c[b.i0[k] + j], d = n >= 0 ? b.drv[n] : -1;
      h += '<li>input <code>' + t.ins[j] + '</code> &larr; ' + (d >= 0 ? '<button class="link" data-k="' + d + '">' + esc(cellName(b, d)) + '</button> <span class="muted">net ' + esc(netName(b, n)) + '</span>'
        : n < 0 ? netName(b, n) : 'from outside this block: <code>' + esc(netName(b, n)) + '</code>') + '</li>';
    }
    h += '</ul>';
    for (j = 0; j < t.outs.length; j++) {
      var o = b.b.c[b.i0[k] + t.nin + j];
      if (o < 0) { h += '<p>Output <code>' + t.outs[j] + '</code> is not used.</p>'; continue; }
      var a = b.loadStart[o], e = b.loadStart[o + 1];
      h += '<p>Output <code>' + t.outs[j] + '</code>, net <code>' + esc(netName(b, o)) + '</code>, ' + (e - a ? 'drives ' + (e - a) + ' input' + (e - a > 1 ? 's' : '') + ' in this block:' : 'leaves this block.') + '</p><ul class="maplist">';
      for (q = a; q < Math.min(e, a + 6); q++) h += '<li><button class="link" data-k="' + b.loads[q] + '">' + esc(cellName(b, b.loads[q])) + '</button></li>';
      if (e - a > 6) h += '<li class="muted">and ' + (e - a - 6) + ' more</li>';
      h += '</ul>';
    }
    h += '<p><button id="mapzoom">Zoom to its transistors</button> <a href="#cell/' + t.cell + '">How a ' + t.cell + ' is built &rarr;</a></p>';
    p.innerHTML = h;
    Array.prototype.forEach.call(p.querySelectorAll('button[data-k]'), function (bt) {
      bt.addEventListener('click', function () { select(inst, +bt.getAttribute('data-k'), true); });
    });
    $('#mapzoom').addEventListener('click', function () { var c = centre(inst, k); view.s = 1.1; view.tx = cw / 2 - c[0] * 1.1; view.ty = ch / 2 - c[1] * 1.1; request(); });
  }
  function select(inst, k, go) {
    sel = k >= 0 ? { inst: inst, k: k } : null;
    if (sel && go) { var c = centre(inst, k); view.tx = cw / 2 - c[0] * view.s; view.ty = ch / 2 - c[1] * view.s; }
    panel(); request();
  }

  /* ---------------------------------------------------------------- input */
  var ptrs = {}, moved = 0, last = null, pinch = 0;
  function pos(e) { var r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  cv.addEventListener('pointerdown', function (e) { try { cv.setPointerCapture(e.pointerId); } catch (err) { /* synthetic pointer */ } ptrs[e.pointerId] = pos(e); moved = 0; last = pos(e); pinch = 0; });
  cv.addEventListener('pointermove', function (e) {
    if (!ptrs[e.pointerId]) return;
    var p = pos(e), ids = Object.keys(ptrs);
    if (ids.length === 2) {
      ptrs[e.pointerId] = p;
      var a = ptrs[ids[0]], b = ptrs[ids[1]], dist = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (pinch) zoomAt(dist / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
      pinch = dist; moved = 99;
    } else {
      view.tx += p[0] - last[0]; view.ty += p[1] - last[1]; moved += Math.abs(p[0] - last[0]) + Math.abs(p[1] - last[1]);
      last = p; ptrs[e.pointerId] = p; request();
    }
  });
  function up(e) {
    if (!ptrs[e.pointerId]) return;
    var p = pos(e);
    delete ptrs[e.pointerId]; pinch = 0;
    var ids = Object.keys(ptrs);
    if (ids.length) { last = ptrs[ids[0]]; return; }
    if (moved < 5) {
      var hit = pick(p[0], p[1]);
      if (hit && hit.k >= 0 && view.s >= S_THUMB) select(hit.inst, hit.k);
      else if (hit && view.s < S_THUMB) fit(hit.inst.x, hit.inst.y, hit.inst.blk.w, hit.inst.blk.h, 0.02);
      else select(null, -1);
    }
  }
  cv.addEventListener('pointerup', up);
  cv.addEventListener('pointercancel', function (e) { delete ptrs[e.pointerId]; pinch = 0; });
  cv.addEventListener('wheel', function (e) { e.preventDefault(); var p = pos(e); zoomAt(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0016)), p[0], p[1]); }, { passive: false });
  cv.addEventListener('keydown', function (e) {
    var step = 80, k = e.key;
    if (k === 'ArrowLeft') view.tx += step; else if (k === 'ArrowRight') view.tx -= step; else if (k === 'ArrowUp') view.ty += step; else if (k === 'ArrowDown') view.ty -= step;
    else if (k === '+' || k === '=') zoomAt(1.5, cw / 2, ch / 2); else if (k === '-' || k === '_') zoomAt(1 / 1.5, cw / 2, ch / 2);
    else if (k === 'f' || k === 'F') fitAll(); else return;
    e.preventDefault(); e.stopPropagation(); request();
  });
  function current() {      // the block under the middle of the view, or PE 0
    var hit = pick(cw / 2, ch / 2);
    return hit ? hit.inst : insts[Math.min(1, insts.length - 1)];
  }
  $('#map-all').addEventListener('click', fitAll);
  $('#map-pe').addEventListener('click', function () { var i = current(); if (i.pe < 0) i = insts[1]; fit(i.x, i.y, i.blk.w, i.blk.h, 0.02); });
  $('#map-gates').addEventListener('click', function () { zoomAt(0.11 / view.s, cw / 2, ch / 2); });
  $('#map-tx').addEventListener('click', function () { if (sel) { var c = centre(sel.inst, sel.k); view.tx = cw / 2 - c[0] * view.s; view.ty = ch / 2 - c[1] * view.s; } zoomAt(0.8 / view.s, cw / 2, ch / 2); });
  $('#map-in').addEventListener('click', function () { zoomAt(1.6, cw / 2, ch / 2); });
  $('#map-out').addEventListener('click', function () { zoomAt(1 / 1.6, cw / 2, ch / 2); });
  // things to find: what the netlist still has a name for
  function showSet(inst, ks) {
    var b = inst.blk, x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    ks.forEach(function (k) { var x = inst.x + b.x[k], y = inst.y + b.row[k] * PITCH; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + T[b.types[k]].w); y1 = Math.max(y1, y + H); });
    fit(x0, y0, x1 - x0, y1 - y0, 0.08);
  }
  var selReg = $('#map-reg'), finds = [], opt = '<option value="">Find…</option>';
  function group(title, blkKey, obj, what) {
    var keys = Object.keys(obj).sort();
    if (!keys.length) return;
    opt += '<optgroup label="' + esc(title) + '">';
    keys.forEach(function (g) { finds.push([blkKey, obj[g]]); opt += '<option value="' + (finds.length - 1) + '">' + esc(g) + ' (' + obj[g].length + ' ' + (obj[g].length === 1 ? what.replace(/s$/, '') : what) + ')</option>'; });
    opt += '</optgroup>';
  }
  group('In a PE: cells that kept a hierarchy name', 'pe', M.pe.groups, 'cells');
  group('In a PE: flip-flops named after what they drive', 'pe', M.pe.regs, 'flip-flops');
  group('Controller and buffer logic: registers', 'glue', M.glue.regs, 'flip-flops');
  selReg.innerHTML = opt;
  selReg.addEventListener('change', function () {
    var f = finds[+selReg.value];
    if (selReg.value === '' || !f) { hl = null; request(); return; }
    var inst = f[0] === 'glue' ? insts[0] : current();
    if (f[0] === 'pe' && inst.pe < 0) inst = insts[1];
    hl = { inst: inst, ks: f[1] };
    showSet(inst, f[1]);
  });
  var byName = null;
  function findName() {
    var q = $('#map-name').value.trim();
    if (!q) return;
    if (!byName) { byName = { pe: {}, glue: {} }; [['pe', PE], ['glue', GL]].forEach(function (x) { (x[1].b.names || []).forEach(function (n, k) { byName[x[0]][n] = k; }); }); }
    var inst = current();
    if (byName.pe[q] != null) { if (inst.pe < 0) inst = insts[1]; select(inst, byName.pe[q], true); if (view.s < S_STICK) zoomAt(0.5 / view.s, cw / 2, ch / 2); }
    else if (byName.glue[q] != null) { select(insts[0], byName.glue[q], true); if (view.s < S_STICK) zoomAt(0.5 / view.s, cw / 2, ch / 2); }
    else $('#maphud').textContent = 'No instance called ' + q + ' in a PE or in the controller and buffer logic.';
  }
  if (M.pe.names) { $('#map-name-go').addEventListener('click', findName); $('#map-name').addEventListener('keydown', function (e) { if (e.key === 'Enter') findName(); e.stopPropagation(); }); }
  else $('#map-find').hidden = true;
  var pathOK = M.pe.path && M.pe.path.every(function (k) { return k >= 0; });
  function togglePath(on) {
    showPath = on == null ? !showPath : on;
    $('#map-path').setAttribute('aria-pressed', String(showPath));
    if (showPath) showSet(insts[1], M.pe.path);
    request();
  }
  if (pathOK) $('#map-path').addEventListener('click', function () { togglePath(); }); else $('#map-path').hidden = true;

  var famCount = FAM.map(function () { return 0; });
  M.types.forEach(function (t, i) { famCount[T[i].fam] += (M.pe.counts[t.label] || 0) * nPE + (M.glue.counts[t.label] || 0); });
  $('#maplegend').innerHTML = FAM.map(function (f, i) {
    return famCount[i] ? '<span><span class="sw" style="background:' + f[2] + ';border-color:#333"></span>' + f[0] + ' ' + famCount[i].toLocaleString('en-US') + '</span>' : '';
  }).join('');
  window.addEventListener('resize', resize);
  var first = true;
  window.ChipMap = { show: function (what) { resize(); if (first && cw) { first = false; fitAll(); panel(); } if (what === 'path' && pathOK) togglePath(true); } };
})();
