#!/usr/bin/env bash
# Synthesizes ONE processing element by itself, many jobs in a row, inside ONE Design Compiler session.
# The session waits for a license once and keeps it until the last job is done, so the jobs do not each
# wait in the license queue (scripts/caddy_pe_queue.sh starts a new session, and a new wait, per job).
#
#   On caddy, inside tmux:   cd ~/ee271-p2 && tcsh
#                            source part2/load_modules.sh
#                            bash scripts/caddy_pe_batch.sh "s5_local 0.8 4" "s5_local 0.8 4 gate" ; exit
#
# Each job is "STEP PERIOD_NS LAT [gate]":
#   STEP    a folder under part2/p3_steps/, or "final" for part2/optimized_verilog/logical
#   LAT     pipeline depth: becomes the PE's default LAT parameter for this job
#   gate    optional: use dc_synth_pe_gate.tcl (clock gating) instead of dc_synth_pe.tcl
#
# Results land in runs/pe/<tag>/ and one line per job in runs/pe/summary.txt as each job finishes, with
# an ESTIMATE of the whole chip's figure of merit at 16, 32 and 64 PEs: area = PEs x this area + 1700,
# power = PEs x this (switching + leakage), cycles = 1801 x ceil(256 / PEs) + 24 + 3 x LAT. Only
# meaningful when slack is MET. The session's full output is build/caddy/pe-batch.log.
# Ctrl-C stops the session (and gives the license back). DRY=1 prepares everything but does not run it.
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
SYN=$REPO/part2/optimized_verilog/synth
RUNS=$REPO/runs/pe
DEFS=$REPO/docs/part2-rtl-src/defines_p16.sv

good() {  # good <dir>: results exist, the compile really ran, and the design is not empty
  [ -s "$1/results.txt" ] || return 1
  grep -q "SEC-50" "$1/compile.log" 2>/dev/null && return 1
  awk '/Total cell area/ {a = $NF} END {exit !(a > 0)}' "$1/results.txt"
}

# ---- called by the session after each job: copy the results to runs/pe/ and write the summary line
if [ "${1:-}" = --finish ]; then
  tag=$2; period=$3; lat=$4; mins=${5:-?}
  work=$REPO/build/caddy/pe-$tag; out=$RUNS/$tag
  mkdir -p "$out"
  if ! good "$work/synth"; then
    cp "$work/synth/compile.log" "$out/compile.log" 2>/dev/null
    err=$(grep -m3 "^Error" "$out/compile.log" 2>/dev/null | tr '\n' ' ' | cut -c1-200)
    line="$tag | ${mins} min | FAILED: ${err:-no results, see runs/pe/$tag/compile.log}"
  else
    rm -rf "$out/logical" "$out/reports"
    cp -r "$work/logical" "$out/"; cp "$work/synth/dc_synth.tcl" "$out/"
    for f in compile.log results.txt reports; do [ -e "$work/synth/$f" ] && cp -r "$work/synth/$f" "$out/"; done
    slack=$(grep -m1 -i "slack" "$out/results.txt" 2>/dev/null | awk '{print $2, $NF}')
    area=$(grep -m1 "Total cell area" "$out/results.txt" 2>/dev/null | awk '{print $NF}')
    est=$(awk -v per="$period" -v a="${area:-0}" -v lat="$lat" '
            function mw(v, u) { return v * (u == "W" ? 1e3 : u == "mW" ? 1 : u == "uW" ? 1e-3 : u == "nW" ? 1e-6 : 1e-9) }
            $1 == "Total" && NF >= 9 { sw = mw($4, $5); lk = mw($6, $7) }
            END { printf "switching %.3f + leakage %.3f mW | chip FoM estimate", sw, lk
                  for (n = 16; n <= 64; n *= 2) {
                    cycles = 1801 * int((256 + n - 1) / n) + 24 + 3 * lat
                    printf " %dPE: %.0f", n, (cycles * per) ^ 2.3 * (n * a + 1700) * n * (sw + lk) * 1e-15 } }' "$out/results.txt")
    line="$tag | ${mins} min | slack ${slack:-none} | PE area ${area:-none} | $est"
  fi
  echo "$line" >> "$RUNS/summary.txt"
  exit 0
fi

# ---- prepare every job's folder, then run them all in one session
if [ "${DRY:-0}" != 1 ] && ! command -v dc_shell-t >/dev/null 2>&1; then
  echo "dc_shell-t not found. Run tcsh, then: source part2/load_modules.sh"; exit 1
fi
export SNPSLMD_QUEUE=true SNPS_MAX_WAITTIME=${SNPS_MAX_WAITTIME:-21600} SNPS_MAX_QUEUETIME=${SNPS_MAX_QUEUETIME:-21600}
mkdir -p "$RUNS" "$REPO/build/caddy"
driver=$REPO/build/caddy/pe-batch.tcl
log=$REPO/build/caddy/pe-batch.log
{
  echo "# Written by scripts/caddy_pe_batch.sh: runs each job's own dc_synth.tcl in this one session."
  echo "set REPO {$REPO}"
  echo "set jobs {"
} > "$driver"
njobs=0
for job in "$@"; do
  read -r step period lat opt <<< "$job"
  tcl=dc_synth_pe.tcl; [ "${opt:-}" = gate ] && tcl=dc_synth_pe_gate.tcl
  tag="$step-l$lat-t$period"; [ "${opt:-}" = gate ] && tag="$tag-gate"
  if good "$RUNS/$tag"; then echo "[$(date +%H:%M)] skip $tag: already has results"; continue; fi
  src=$REPO/part2/p3_steps/$step/logical; [ "$step" = final ] && src=$REPO/part2/optimized_verilog/logical
  if [ ! -d "$src" ] || [ ! -f "$SYN/$tcl" ]; then echo "[$(date +%H:%M)] skip $tag: no $src or no $SYN/$tcl"; continue; fi
  work=$REPO/build/caddy/pe-$tag
  rm -rf "$work"; mkdir -p "$work/synth"
  cp -r "$src" "$work/logical"
  sed -i "s/parameter int LAT *= *[0-9]*/parameter int LAT = $lat/" "$work/logical/processing_element.sv"
  grep -q "parameter int LAT = $lat" "$work/logical/processing_element.sv" || { echo "[$(date +%H:%M)] skip $tag: no LAT parameter in processing_element.sv"; continue; }
  sed '/^exit[[:space:]]*$/d' "$SYN/$tcl" > "$work/synth/dc_synth.tcl"     # the session must not exit after one job
  cp -r "$SYN/macros" "$work/synth/"
  ln -s "$REPO/part2/unoptimized_verilog/synth/lib" "$work/synth/lib"
  cp "$DEFS" "$work/synth/defines.sv"    # the PE does not depend on the PE count
  echo "  {$tag $work/synth $period $lat}" >> "$driver"
  njobs=$((njobs + 1))
done
cat >> "$driver" <<'TCL'
}
foreach j $jobs {
    set tag    [lindex $j 0]
    set dir    [lindex $j 1]
    set period [lindex $j 2]
    set lat    [lindex $j 3]
    set t0 [clock seconds]
    set tries 0
    while {1} {
        incr tries
        cd $dir
        file delete -force reports netlist results.txt compile.log
        set DESIGN_TARGET processing_element
        set CLK_PERIOD    $period
        set TARGET_AREA   150000
        redirect -file compile.log { catch { source -echo -verbose dc_synth.tcl } batch_err }
        # No license (the queue timed out): wait and run the same job again.
        set fh [open compile.log r]; set txt [read $fh]; close $fh
        if {[string first "SEC-50" $txt] >= 0 && $tries < 200} {
            puts "BATCH $tag: no license free on try $tries, waiting 120 s"
            sh sleep 120
            continue
        }
        break
    }
    set mins [expr {([clock seconds] - $t0) / 60}]
    catch { sh bash $REPO/scripts/caddy_pe_batch.sh --finish $tag $period $lat $mins }
    puts "BATCH done $tag"
}
exit
TCL
if [ $njobs = 0 ]; then echo "nothing to run"; echo "QUEUE DONE"; exit 0; fi
echo "[$(date +%H:%M)] $njobs job(s) in one session. Waiting for a license if none is free; then one line per finished job."
if [ "${DRY:-0}" = 1 ]; then echo "DRY: wrote $driver"; exit 0; fi
pid=
trap 'if [ -n "$pid" ]; then kill -TERM -- -$pid 2>/dev/null; fi; echo; echo "QUEUE STOPPED"; exit 130' INT TERM
touch "$RUNS/summary.txt"; shown=$(wc -l < "$RUNS/summary.txt")
show_new() {
  total=$(wc -l < "$RUNS/summary.txt")
  if [ "$total" -gt "$shown" ]; then
    tail -n +"$((shown + 1))" "$RUNS/summary.txt" | while IFS= read -r l; do echo "[$(date +%H:%M)] done  $l"; done
    shown=$total
  fi
}
set -m
( cd "$REPO/build/caddy" && exec dc_shell-t -64bit -x "source $driver" < /dev/null > "$log" 2>&1 ) &
pid=$!
set +m
while kill -0 $pid 2>/dev/null; do show_new; sleep 10; done
wait $pid 2>/dev/null
show_new
echo "QUEUE DONE"
