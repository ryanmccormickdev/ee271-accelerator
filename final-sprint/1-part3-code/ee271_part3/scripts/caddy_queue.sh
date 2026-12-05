#!/usr/bin/env bash
# Runs Design Compiler jobs one after another on caddy, unattended, holding one license.
#
#   On caddy, inside tmux:   cd ~/ee271-p2 && tcsh
#                            source part2/load_modules.sh
#                            bash scripts/caddy_queue.sh "s1_base 1.5 16" "s2_pipeline 1.5 16" ; exit
#
# Each job is "STEP PERIOD_NS PE_COUNT [LAT=n] [GUARD=x] [TCL]":
#   STEP    a folder under part2/p3_steps/ (its logical/*.sv is what gets synthesized),
#           or "final" for part2/optimized_verilog/logical
#   LAT=n   optional: set "localparam int LAT" in top.sv to n for this job (pipeline depth); tag gets -l<n>
#   GUARD=x optional: PE_GUARD for the bottom-up script (stage 1 compiles the PE at PERIOD - x); tag gets -g<x>
#   TCL     optional: another script in part2/optimized_verilog/synth/ to use instead of dc_synth.tcl
# A result in runs/ that was made from other RTL or another script than the job would use now is moved to
# build/caddy/_stale/ and the job runs again (this happens when the repo was updated after that run).
#
# Every job runs in its own copy under build/caddy/<tag>/, so jobs never touch each other's files.
# Results land in runs/<tag>/ (compile.log, results.txt, reports/, the RTL and the script that made them),
# and one line per job is appended to runs/summary.txt. A job that already has good results is skipped.
#
# Licenses: when the class has every Design Compiler license checked out, the tool does not stop. It prints
# "All 'DC-Expert' licenses are in use (SEC-50)", skips the compile and reports an empty design (area 0).
# This script asks the license server to queue us instead (the SNPS* variables below). If the error still
# appears, it stops that attempt, waits RETRY_WAIT seconds (default 120) and tries the same job again, up
# to MAX_TRIES times (default 200). Ctrl-C stops the running job and the queue. Failed attempts never reach runs/; the last one's log stays in
# build/caddy/<tag>/synth/compile.log. Old empty results in runs/ are moved to build/caddy/_failed/.
#
# DRY=1 does everything except run Design Compiler (for testing this script).
set -u
export SNPSLMD_QUEUE=true SNPS_MAX_WAITTIME=${SNPS_MAX_WAITTIME:-21600} SNPS_MAX_QUEUETIME=${SNPS_MAX_QUEUETIME:-21600}
pid=
trap 'if [ -n "$pid" ]; then kill -TERM -- -$pid 2>/dev/null; fi; echo; echo "QUEUE STOPPED"; exit 130' INT TERM
RETRY_WAIT=${RETRY_WAIT:-120}
MAX_TRIES=${MAX_TRIES:-200}

good() {  # good <dir>: results exist, the compile really ran, and the design is not empty
  [ -s "$1/results.txt" ] || return 1
  grep -q "SEC-50" "$1/compile.log" 2>/dev/null && return 1
  awk '/Total cell area/ {a = $NF} END {exit !(a > 0)}' "$1/results.txt"
}
REPO=$(cd "$(dirname "$0")/.." && pwd)
SYN=$REPO/part2/optimized_verilog/synth
RUNS=$REPO/runs
DEFS=$REPO/docs/part2-rtl-src/defines_p16.sv
if [ "${DRY:-0}" != 1 ] && ! command -v dc_shell-t >/dev/null 2>&1; then
  echo "dc_shell-t not found. Run tcsh, then: source part2/load_modules.sh"; exit 1
fi
mkdir -p "$RUNS"
for job in "$@"; do
  read -r step period pes extra <<< "$job"
  tcl=dc_synth.tcl; setlat=; guard=
  for w in $extra; do case "$w" in LAT=*) setlat=${w#LAT=} ;; GUARD=*) guard=${w#GUARD=} ;; *) tcl=$w ;; esac; done
  tag="$step-p$pes-t$period"; [ -n "$setlat" ] && tag="$tag-l$setlat"; [ -n "$guard" ] && tag="$tag-g$guard"
  [ "$tcl" != dc_synth.tcl ] && tag="$tag-$(basename "$tcl" .tcl)"
  out=$RUNS/$tag
  src=$REPO/part2/p3_steps/$step/logical; [ "$step" = final ] && src=$REPO/part2/optimized_verilog/logical
  if [ ! -d "$src" ] || [ ! -f "$SYN/$tcl" ]; then echo "[$(date +%H:%M)] skip $tag: no $src or no $SYN/$tcl"; continue; fi
  # The script this job will run: the chosen one, with PE_GUARD replaced if GUARD= was given.
  mkdir -p "$REPO/build/caddy"; want=$REPO/build/caddy/.want-$tag.tcl
  if [ -n "$guard" ]; then
    sed "s/set PE_GUARD [0-9.]* }/set PE_GUARD $guard }/" "$SYN/$tcl" > "$want"
    grep -q "set PE_GUARD $guard }" "$want" || { echo "[$(date +%H:%M)] skip $tag: $tcl has no PE_GUARD to set"; continue; }
  else
    cp "$SYN/$tcl" "$want"
  fi
  if good "$out"; then
    # Same RTL (top.sv aside, which LAT= edits) and same script as now? Then keep it. Otherwise it is stale.
    if diff -rq -x top.sv "$out/logical" "$src" >/dev/null 2>&1 && cmp -s "$out/dc_synth.tcl" "$want"; then
      echo "[$(date +%H:%M)] skip $tag: already has results"; continue
    fi
    mkdir -p "$REPO/build/caddy/_stale"; rm -rf "$REPO/build/caddy/_stale/$tag"; mv "$out" "$REPO/build/caddy/_stale/$tag"
    [ -f "$RUNS/summary.txt" ] && { grep -v "^$tag |" "$RUNS/summary.txt" > "$RUNS/summary.tmp"; mv "$RUNS/summary.tmp" "$RUNS/summary.txt"; }
    echo "[$(date +%H:%M)] $tag: the earlier result was made from different RTL or script; moved to build/caddy/_stale/"
  fi
  if [ -e "$out" ]; then   # left by a run that had no license: keep it out of runs/
    mkdir -p "$REPO/build/caddy/_failed"; rm -rf "$REPO/build/caddy/_failed/$tag"; mv "$out" "$REPO/build/caddy/_failed/$tag"
    [ -f "$RUNS/summary.txt" ] && { grep -v "^$tag |" "$RUNS/summary.txt" > "$RUNS/summary.tmp"; mv "$RUNS/summary.tmp" "$RUNS/summary.txt"; }
    echo "[$(date +%H:%M)] $tag: moved the earlier empty result (no license) to build/caddy/_failed/"
  fi
  work=$REPO/build/caddy/$tag
  echo "[$(date +%H:%M)] start $tag (repo at $(git -C "$REPO" log -1 --format=%h 2>/dev/null || echo unknown), PE $(grep -q opd_valid "$src/processing_element.sv" && echo "has opd_valid" || echo "has no opd_valid"), script $(grep -q "stage 1" "$want" && echo bottom-up || echo flat))"
  t0=$(date +%s); try=0; ok=0
  while [ $try -lt "$MAX_TRIES" ]; do
    try=$((try + 1))
    rm -rf "$work"; mkdir -p "$work/synth"
    cp -r "$src" "$work/logical"
    if [ -n "$setlat" ]; then
      sed -i "s/localparam int LAT *= *[0-9]*;/localparam int LAT = $setlat;/" "$work/logical/top.sv"
      grep -q "localparam int LAT = $setlat;" "$work/logical/top.sv" || { echo "[$(date +%H:%M)] skip $tag: no LAT in top.sv"; continue 2; }
    fi
    cp "$SYN/Makefile" "$work/synth/"; cp "$want" "$work/synth/dc_synth.tcl"; cp -r "$SYN/macros" "$work/synth/"
    ln -s "$REPO/part2/unoptimized_verilog/synth/lib" "$work/synth/lib"
    # defines.sv for this PE count: the same file ivd-gv writes (only these three lines depend on the PE count)
    sed -e "s/^\`define PE_COUNT .*/\`define PE_COUNT $pes/" \
        -e "s/^\`define MEM0_BITWIDTH .*/\`define MEM0_BITWIDTH   $((32 * pes))/" \
        -e "s/^\`define MEM2_BITWIDTH .*/\`define MEM2_BITWIDTH   $((32 * pes))/" "$DEFS" > "$work/synth/defines.sv"
    if [ "${DRY:-0}" = 1 ]; then ok=1; break; fi
    # Run in its own process group (set -m) so a license failure can be stopped without waiting for the reports.
    set -m
    ( cd "$work/synth" && exec make synthesize VG=true CLK_PERIOD="$period" < /dev/null > /dev/null 2>&1 ) &
    pid=$!
    set +m
    while kill -0 $pid 2>/dev/null; do
      if grep -q "SEC-50" "$work/synth/compile.log" 2>/dev/null; then
        kill -TERM -- -$pid 2>/dev/null || kill -TERM $pid 2>/dev/null
        sleep 5; kill -KILL -- -$pid 2>/dev/null
        break
      fi
      sleep 10
    done
    wait $pid 2>/dev/null
    if good "$work/synth"; then ok=1; break; fi
    if grep -q "SEC-50" "$work/synth/compile.log" 2>/dev/null; then why="no license free"; else why="no results (see $work/synth/compile.log)"; fi
    echo "[$(date +%H:%M)] $tag: try $try failed: $why. Trying again in ${RETRY_WAIT} s."
    sleep "$RETRY_WAIT"
  done
  mins=$(( ($(date +%s) - t0) / 60 ))
  if [ $ok != 1 ]; then echo "[$(date +%H:%M)] GAVE UP on $tag after $try tries ($mins min)"; continue; fi
  mkdir -p "$out"
  cp -r "$work/logical" "$out/"; cp "$work/synth/dc_synth.tcl" "$work/synth/defines.sv" "$out/"
  for f in compile.log results.txt reports; do [ -e "$work/synth/$f" ] && cp -r "$work/synth/$f" "$out/"; done
  slack=$(grep -m1 -i "slack" "$out/results.txt" 2>/dev/null | awk '{print $2, $NF}')
  area=$(grep -m1 "Total cell area" "$out/results.txt" 2>/dev/null | awk '{print $NF}')
  dyn=$(grep -m1 "Total Dynamic Power" "$out/results.txt" 2>/dev/null | awk '{print $5, $6}')
  leak=$(grep -m1 "Cell Leakage Power" "$out/results.txt" 2>/dev/null | awk '{print $5, $6}')
  # Figure of merit. Power = switching + leakage, without internal power (staff, Ed #351), read from the "Total"
  # row of the power table: Internal, Switching, Leakage, Total, each followed by its unit.
  # Cycles for the three tests together: 1801 per tile and 8 fixed per test, plus the pipeline latency LAT
  # (top.sv) once per test. Only meaningful when slack is MET.
  lat=$(sed -n 's/.*localparam int LAT *= *\([0-9]*\).*/\1/p' "$out/logical/top.sv" | head -1)
  fom=$(awk -v pes="$pes" -v per="$period" -v a="${area:-0}" -v lat="${lat:-0}" '
          function mw(v, u) { return v * (u == "W" ? 1e3 : u == "mW" ? 1 : u == "uW" ? 1e-3 : u == "nW" ? 1e-6 : 1e-9) }
          $1 == "Total" && NF >= 9 { sw = mw($4, $5); lk = mw($6, $7) }
          END { tiles = int((256 + pes - 1) / pes); cycles = 1801 * tiles + 24 + 3 * lat
                printf "%.0f (switching %.2f + leakage %.2f mW)", (cycles * per) ^ 2.3 * a * (sw + lk) * 1e-15, sw, lk }' "$out/results.txt")
  line="$tag | ${mins} min | slack ${slack:-none} | area ${area:-none} | dynamic ${dyn:-none} | leakage ${leak:-none} | FoM $fom"
  echo "$line" >> "$RUNS/summary.txt"
  echo "[$(date +%H:%M)] done  $line"
done
echo "QUEUE DONE"
