#!/usr/bin/env bash
# Synthesizes ONE processing element by itself, job after job. A PE alone takes minutes where the whole
# chip takes an hour or more, and the chip is 16+ copies of it plus about 1% of other logic, so this is
# how we explore clock period, pipeline depth and synthesis options. Final numbers still come from a
# whole-chip run (scripts/caddy_queue.sh).
#
#   On caddy, inside tmux:   cd ~/ee271-p2 && tcsh
#                            source part2/load_modules.sh
#                            bash scripts/caddy_pe_queue.sh "s5_local 0.8 4" "s5_local 0.8 4 gate" ; exit
#
# Each job is "STEP PERIOD_NS LAT [gate]":
#   STEP    a folder under part2/p3_steps/, or "final" for part2/optimized_verilog/logical
#   LAT     pipeline depth: becomes the PE's default LAT parameter for this job
#   gate    optional: use dc_synth_pe_gate.tcl (clock gating) instead of dc_synth_pe.tcl
#
# Results land in runs/pe/<tag>/ and one line per job in runs/pe/summary.txt, with an ESTIMATE of the
# whole chip's figure of merit at 16, 32 and 64 PEs: area = PEs x this area + 1700, power = PEs x this
# (switching + leakage), cycles = 1801 x ceil(256 / PEs) + 24 + 3 x LAT. Only meaningful when slack is MET.
#
# No license: waits and retries, like caddy_queue.sh. Any other failure is reported once and skipped.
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
RUNS=$REPO/runs/pe
DEFS=$REPO/docs/part2-rtl-src/defines_p16.sv
if [ "${DRY:-0}" != 1 ] && ! command -v dc_shell-t >/dev/null 2>&1; then
  echo "dc_shell-t not found. Run tcsh, then: source part2/load_modules.sh"; exit 1
fi
mkdir -p "$RUNS"
for job in "$@"; do
  read -r step period lat opt <<< "$job"
  tcl=dc_synth_pe.tcl; [ "${opt:-}" = gate ] && tcl=dc_synth_pe_gate.tcl
  tag="$step-l$lat-t$period"; [ "${opt:-}" = gate ] && tag="$tag-gate"
  out=$RUNS/$tag
  if good "$out"; then echo "[$(date +%H:%M)] skip $tag: already has results"; continue; fi
  src=$REPO/part2/p3_steps/$step/logical; [ "$step" = final ] && src=$REPO/part2/optimized_verilog/logical
  if [ ! -d "$src" ] || [ ! -f "$SYN/$tcl" ]; then echo "[$(date +%H:%M)] skip $tag: no $src or no $SYN/$tcl"; continue; fi
  work=$REPO/build/caddy/pe-$tag
  echo "[$(date +%H:%M)] start $tag"
  t0=$(date +%s); try=0; ok=0
  while [ $try -lt "$MAX_TRIES" ]; do
    try=$((try + 1))
    rm -rf "$work"; mkdir -p "$work/synth"
    cp -r "$src" "$work/logical"
    sed -i "s/parameter int LAT *= *[0-9]*/parameter int LAT = $lat/" "$work/logical/processing_element.sv"
    grep -q "parameter int LAT = $lat" "$work/logical/processing_element.sv" || { echo "[$(date +%H:%M)] skip $tag: no LAT parameter in processing_element.sv"; continue 2; }
    cp "$SYN/Makefile" "$work/synth/"; cp "$SYN/$tcl" "$work/synth/dc_synth.tcl"; cp -r "$SYN/macros" "$work/synth/"
    ln -s "$REPO/part2/unoptimized_verilog/synth/lib" "$work/synth/lib"
    cp "$DEFS" "$work/synth/defines.sv"    # the PE does not depend on the PE count
    if [ "${DRY:-0}" = 1 ]; then ok=1; break; fi
    set -m
    ( cd "$work/synth" && exec make synthesize VG=true CLK_PERIOD="$period" DESIGN_TARGET=processing_element < /dev/null > /dev/null 2>&1 ) &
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
    if grep -q "SEC-50" "$work/synth/compile.log" 2>/dev/null; then
      echo "[$(date +%H:%M)] $tag: try $try: no license free. Trying again in ${RETRY_WAIT} s."
      sleep "$RETRY_WAIT"
    else
      break     # a real failure: retrying will not help
    fi
  done
  mins=$(( ($(date +%s) - t0) / 60 ))
  if [ $ok != 1 ]; then
    mkdir -p "$out"; cp "$work/synth/compile.log" "$out/compile.log" 2>/dev/null
    err=$(grep -m3 "^Error" "$out/compile.log" 2>/dev/null | tr '\n' ' ' | cut -c1-200)
    line="$tag | ${mins} min | FAILED: ${err:-no results, see runs/pe/$tag/compile.log}"
    echo "$line" >> "$RUNS/summary.txt"; echo "[$(date +%H:%M)] done  $line"
    continue
  fi
  mkdir -p "$out"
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
  echo "$line" >> "$RUNS/summary.txt"
  echo "[$(date +%H:%M)] done  $line"
done
echo "QUEUE DONE"
