#!/usr/bin/env bash
# Runs Design Compiler jobs one after another on caddy, unattended, holding one license.
#
#   On caddy, inside tmux:   cd ~/ee271-p2 && tcsh
#                            source part2/load_modules.sh
#                            bash scripts/caddy_queue.sh "s1_base 1.5 16" "s2_pipeline 1.5 16" ; exit
#
# Each job is "STEP PERIOD_NS PE_COUNT [TCL]":
#   STEP    a folder under part2/p3_steps/ (its logical/*.sv is what gets synthesized),
#           or "final" for part2/optimized_verilog/logical
#   TCL     optional: another script in part2/optimized_verilog/synth/ to use instead of dc_synth.tcl
#
# Every job runs in its own copy under build/caddy/<tag>/, so jobs never touch each other's files.
# Results land in runs/<tag>/ (compile.log, results.txt, reports/, the RTL and the script that made them),
# and one line per job is appended to runs/summary.txt. A job that already has results is skipped.
# DRY=1 does everything except run Design Compiler (for testing this script).
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
SYN=$REPO/part2/optimized_verilog/synth
RUNS=$REPO/runs
DEFS=$REPO/docs/part2-rtl-src/defines_p16.sv
if [ "${DRY:-0}" != 1 ] && ! command -v dc_shell-t >/dev/null 2>&1; then
  echo "dc_shell-t not found. Run tcsh, then: source part2/load_modules.sh"; exit 1
fi
mkdir -p "$RUNS"
for job in "$@"; do
  read -r step period pes tcl <<< "$job"
  tcl=${tcl:-dc_synth.tcl}
  tag="$step-p$pes-t$period"; [ "$tcl" != dc_synth.tcl ] && tag="$tag-$(basename "$tcl" .tcl)"
  out=$RUNS/$tag
  if [ -s "$out/results.txt" ]; then echo "[$(date +%H:%M)] skip $tag: already has results"; continue; fi
  src=$REPO/part2/p3_steps/$step/logical; [ "$step" = final ] && src=$REPO/part2/optimized_verilog/logical
  if [ ! -d "$src" ] || [ ! -f "$SYN/$tcl" ]; then echo "[$(date +%H:%M)] skip $tag: no $src or no $SYN/$tcl"; continue; fi
  work=$REPO/build/caddy/$tag
  rm -rf "$work"; mkdir -p "$work/synth"
  cp -r "$src" "$work/logical"
  cp "$SYN/Makefile" "$work/synth/"; cp "$SYN/$tcl" "$work/synth/dc_synth.tcl"; cp -r "$SYN/macros" "$work/synth/"
  ln -s "$REPO/part2/unoptimized_verilog/synth/lib" "$work/synth/lib"
  # defines.sv for this PE count: the same file ivd-gv writes (only these three lines depend on the PE count)
  sed -e "s/^\`define PE_COUNT .*/\`define PE_COUNT $pes/" \
      -e "s/^\`define MEM0_BITWIDTH .*/\`define MEM0_BITWIDTH   $((32 * pes))/" \
      -e "s/^\`define MEM2_BITWIDTH .*/\`define MEM2_BITWIDTH   $((32 * pes))/" "$DEFS" > "$work/synth/defines.sv"
  echo "[$(date +%H:%M)] start $tag"
  t0=$(date +%s)
  if [ "${DRY:-0}" != 1 ]; then
    ( cd "$work/synth" && make synthesize VG=true CLK_PERIOD="$period" > /dev/null 2>&1 )
  fi
  mins=$(( ($(date +%s) - t0) / 60 ))
  mkdir -p "$out"
  cp -r "$work/logical" "$out/"; cp "$work/synth/dc_synth.tcl" "$work/synth/defines.sv" "$out/"
  for f in compile.log results.txt reports; do [ -e "$work/synth/$f" ] && cp -r "$work/synth/$f" "$out/"; done
  slack=$(grep -m1 -i "slack" "$out/results.txt" 2>/dev/null | awk '{print $2, $NF}')
  area=$(grep -m1 "Total cell area" "$out/results.txt" 2>/dev/null | awk '{print $NF}')
  dyn=$(grep -m1 "Total Dynamic Power" "$out/results.txt" 2>/dev/null | awk '{print $5, $6}')
  leak=$(grep -m1 "Cell Leakage Power" "$out/results.txt" 2>/dev/null | awk '{print $5, $6}')
  line="$tag | ${mins} min | slack ${slack:-none} | area ${area:-none} | dynamic ${dyn:-none} | leakage ${leak:-none}"
  echo "$line" >> "$RUNS/summary.txt"
  echo "[$(date +%H:%M)] done  $line"
done
echo "QUEUE DONE"
