#!/usr/bin/env bash
# Synthesis jobs run one after another inside ONE Design Compiler session. The session waits for a
# license once and keeps it; each job after that starts at once. Two kinds of job:
#
#   "STEP PERIOD_NS LAT [gate]"             one processing element by itself (about 5 minutes).
#                                           Gives an ESTIMATE of the whole chip's figure of merit.
#   "chip STEP PERIOD_NS LAT PES [gate]"    the whole chip, bottom-up (dc_synth_bu.tcl): the PE is
#                                           synthesized once and reused PES times. Gives the REAL
#                                           figure of merit, from the staff's reports on top.
#
#   STEP    a folder under part2/p3_steps/, or "final" for part2/optimized_verilog/logical
#   LAT     pipeline depth (the PE's LAT parameter, and LAT in top.sv for a chip job)
#   gate    optional: automatic clock gating (compile_ultra -gate_clock)
#
#   On caddy, inside tmux:   cd ~/ee271-p2 && git pull && tcsh
#                            source part2/load_modules.sh
#                            bash scripts/caddy_batch.sh "s6_isolate 1.2 3" "chip s6_isolate 1.3 3 16" ; exit
#
# ADDING JOBS TO A RUNNING SESSION: run the same command again from any other shell on caddy (no
# tcsh or modules needed). The new jobs join the end of the running session's list, with no new
# license wait. After its last job the session waits IDLE_MIN minutes (default 10) for more, then
# exits and gives the license back.
#
# A SECOND SESSION: put BATCH=2 in front (BATCH=2 bash scripts/caddy_batch.sh ...). It has its own job
# list; adding jobs to it also needs BATCH=2. Do not give the same job to both sessions.
#
# Results: runs/pe/<tag>/ and runs/pe/summary.txt (PE jobs), runs/<tag>/ and runs/summary.txt (chip
# jobs). The session's own output is build/caddy/pe-batch.log. Ctrl-C stops the session.
# Cycles for the three tests together = 1801 x ceil(256 / PES) + 24 + 3 x (LAT - 1).
# DRY=1 prepares everything but does not start a session.
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
SYN=$REPO/part2/optimized_verilog/synth
RUNS=$REPO/runs
DEFS=$REPO/docs/part2-rtl-src/defines_p16.sv
B=${BATCH:-}                                   # BATCH=2 names a second, separate session (2 at most: staff rule)
QUEUE=$REPO/build/caddy/pe-queue$B.txt
PIDF=$REPO/build/caddy/pe-batch$B.pid
IDLE_MIN=${IDLE_MIN:-10}

good() {  # good <dir>: results exist, the compile really ran, and the design is not empty
  [ -s "$1/results.txt" ] || return 1
  grep -q "SEC-50" "$1/compile.log" 2>/dev/null && return 1
  awk '/Total cell area/ {a = $NF} END {exit !(a > 0)}' "$1/results.txt"
}

# ---- called by the session after each job: copy the results to runs/ and write the summary line
if [ "${1:-}" = --finish ]; then
  kind=$2; tag=$3; period=$4; lat=$5; pes=$6; mins=${7:-?}
  if [ "$kind" = chip ]; then work=$REPO/build/caddy/chip-$tag; out=$RUNS/$tag; sum=$RUNS/summary.txt
  else                        work=$REPO/build/caddy/pe-$tag;   out=$RUNS/pe/$tag; sum=$RUNS/pe/summary.txt; fi
  mkdir -p "$out"
  if ! good "$work/synth"; then
    cp "$work/synth/compile.log" "$out/compile.log" 2>/dev/null
    err=$(grep -m3 "^Error" "$out/compile.log" 2>/dev/null | tr '\n' ' ' | cut -c1-200)
    line="$tag | ${mins} min | FAILED: ${err:-no results, see $out/compile.log}"
  else
    rm -rf "$out/logical" "$out/reports"
    cp -r "$work/logical" "$out/"; cp "$work/synth/dc_synth.tcl" "$work/synth/defines.sv" "$out/"
    for f in compile.log results.txt reports; do [ -e "$work/synth/$f" ] && cp -r "$work/synth/$f" "$out/"; done
    slack=$(grep -m1 -i "slack" "$out/results.txt" 2>/dev/null | awk '{print $2, $NF}')
    area=$(grep -m1 "Total cell area" "$out/results.txt" 2>/dev/null | awk '{print $NF}')
    est=$(awk -v kind="$kind" -v per="$period" -v a="${area:-0}" -v lat="$lat" -v pes="$pes" '
            function mw(v, u) { return v * (u == "W" ? 1e3 : u == "mW" ? 1 : u == "uW" ? 1e-3 : u == "nW" ? 1e-6 : 1e-9) }
            function cyc(n) { return 1801 * int((256 + n - 1) / n) + 24 + 3 * (lat - 1) }
            $1 == "Total" && NF >= 9 { sw = mw($4, $5); lk = mw($6, $7) }
            END { printf "switching %.3f + leakage %.3f mW | ", sw, lk
                  if (kind == "chip") printf "FoM %.0f", (cyc(pes) * per) ^ 2.3 * a * (sw + lk) * 1e-15
                  else { printf "chip FoM estimate"
                         for (n = 16; n <= 64; n *= 2)
                           printf " %dPE: %.0f", n, (cyc(n) * per) ^ 2.3 * (n * a + 1700) * n * (sw + lk) * 1e-15 } }' "$out/results.txt")
    what="PE area"; [ "$kind" = chip ] && what="area"
    line="$tag | ${mins} min | slack ${slack:-none} | $what ${area:-none} | $est"
  fi
  echo "$line" >> "$sum"
  exit 0
fi

# ---- prepare every job's folder and make its line for the session's list
mkdir -p "$RUNS/pe" "$REPO/build/caddy"
newlines=()
for job in "$@"; do
  read -r w1 w2 w3 w4 w5 w6 <<< "$job"
  if [ "$w1" = chip ]; then kind=chip; step=$w2; period=$w3; lat=$w4; pes=$w5; opt=${w6:-}
  else                      kind=pe;   step=$w1; period=$w2; lat=$w3; pes=0;   opt=${w4:-}; fi
  gate=0; [ "$opt" = gate ] && gate=1
  if [ -z "${lat:-}" ] || { [ $kind = chip ] && [ -z "${pes:-}" ]; }; then echo "[$(date +%H:%M)] skip \"$job\": not enough fields"; continue; fi
  if [ $kind = chip ]; then
    tag="$step-p$pes-t$period-l$lat-bu"; [ $gate = 1 ] && tag="$tag-gate"
    out=$RUNS/$tag; work=$REPO/build/caddy/chip-$tag; tcl=dc_synth_bu.tcl
  else
    tag="$step-l$lat-t$period"; [ $gate = 1 ] && tag="$tag-gate"
    out=$RUNS/pe/$tag; work=$REPO/build/caddy/pe-$tag; tcl=dc_synth_pe.tcl
  fi
  if good "$out"; then echo "[$(date +%H:%M)] skip $tag: already has results"; continue; fi
  src=$REPO/part2/p3_steps/$step/logical; [ "$step" = final ] && src=$REPO/part2/optimized_verilog/logical
  if [ ! -d "$src" ] || [ ! -f "$SYN/$tcl" ]; then echo "[$(date +%H:%M)] skip $tag: no $src or no $SYN/$tcl"; continue; fi
  rm -rf "$work"; mkdir -p "$work/synth"
  cp -r "$src" "$work/logical"
  sed -i.bak "s/parameter int LAT *= *[0-9]*/parameter int LAT = $lat/" "$work/logical/processing_element.sv"
  grep -q "parameter int LAT = $lat" "$work/logical/processing_element.sv" || { echo "[$(date +%H:%M)] skip $tag: no LAT parameter in processing_element.sv"; continue; }
  if [ $kind = chip ]; then
    sed -i.bak "s/localparam int LAT *= *[0-9]*;/localparam int LAT = $lat;/" "$work/logical/top.sv"
    grep -q "localparam int LAT = $lat;" "$work/logical/top.sv" || { echo "[$(date +%H:%M)] skip $tag: no LAT in top.sv"; continue; }
    # defines.sv for this PE count: the same file ivd-gv writes (only these three lines depend on the PE count)
    sed -e "s/^\`define PE_COUNT .*/\`define PE_COUNT $pes/" \
        -e "s/^\`define MEM0_BITWIDTH .*/\`define MEM0_BITWIDTH   $((32 * pes))/" \
        -e "s/^\`define MEM2_BITWIDTH .*/\`define MEM2_BITWIDTH   $((32 * pes))/" "$DEFS" > "$work/synth/defines.sv"
  else
    cp "$DEFS" "$work/synth/defines.sv"    # the PE does not depend on the PE count
  fi
  rm -f "$work/logical/"*.bak
  sed '/^exit[[:space:]]*$/d' "$SYN/$tcl" > "$work/synth/dc_synth.tcl"     # the session must not exit after one job
  cp -r "$SYN/macros" "$work/synth/"
  mkdir -p "$work/synth/FreePDK_45nm"   # the design library folder: the tool only creates it for a session's first job
  ln -s "$REPO/part2/unoptimized_verilog/synth/lib" "$work/synth/lib"
  newlines+=("$kind $tag $work/synth $period $lat $pes $gate")
done
if [ ${#newlines[@]} = 0 ]; then echo "nothing to run"; exit 0; fi

# ---- a session is already running: hand it the new jobs and leave
if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then
  printf '%s\n' "${newlines[@]}" >> "$QUEUE"
  echo "[$(date +%H:%M)] added ${#newlines[@]} job(s) to the running session (no new license wait)."
  echo "Their result lines appear in the window that started the session, and in runs/pe/summary.txt and runs/summary.txt."
  exit 0
fi

# ---- start a session
if [ "${DRY:-0}" != 1 ] && ! command -v dc_shell-t >/dev/null 2>&1; then
  echo "dc_shell-t not found. Run tcsh, then: source part2/load_modules.sh"; exit 1
fi
export SNPSLMD_QUEUE=true SNPS_MAX_WAITTIME=${SNPS_MAX_WAITTIME:-21600} SNPS_MAX_QUEUETIME=${SNPS_MAX_QUEUETIME:-21600}
driver=$REPO/build/caddy/pe-batch$B.tcl
log=$REPO/build/caddy/pe-batch$B.log
printf '%s\n' "${newlines[@]}" > "$QUEUE"
{
  echo "# Written by scripts/caddy_batch.sh: runs each job's own dc_synth.tcl in this one session."
  echo "set REPO {$REPO}"
  echo "set QUEUE {$QUEUE}"
  echo "set IDLE_MAX $((IDLE_MIN * 60))"
} > "$driver"
cat >> "$driver" <<'TCL'
set ndone 0
set idle 0
while {1} {
    set lines {}
    if {[file exists $QUEUE]} {
        set fh [open $QUEUE r]; set lines [split [string trim [read $fh]] "\n"]; close $fh
    }
    if {$ndone >= [llength $lines]} {
        if {$idle >= $IDLE_MAX} { break }
        sh sleep 20
        incr idle 20
        continue
    }
    set idle 0
    set j [lindex $lines $ndone]
    incr ndone
    set kind   [lindex $j 0]
    set tag    [lindex $j 1]
    set dir    [lindex $j 2]
    set period [lindex $j 3]
    set lat    [lindex $j 4]
    set pes    [lindex $j 5]
    set gate   [lindex $j 6]
    set t0 [clock seconds]
    set tries 0
    while {1} {
        incr tries
        cd $dir
        file delete -force reports netlist results.txt compile.log
        file mkdir FreePDK_45nm
        if {$kind eq "chip"} { set DESIGN_TARGET top } else { set DESIGN_TARGET processing_element }
        set CLK_PERIOD    $period
        set TARGET_AREA   150000
        set GATE          $gate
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
    catch { sh bash $REPO/scripts/caddy_batch.sh --finish $kind $tag $period $lat $pes $mins }
    puts "BATCH done $tag"
}
exit
TCL
echo "[$(date +%H:%M)] ${#newlines[@]} job(s) in one session. Waiting for a license if none is free; then one line per finished job."
echo "           To add jobs while it runs: the same command from another shell. It exits $IDLE_MIN min after its last job."
if [ "${DRY:-0}" = 1 ]; then echo "DRY: wrote $driver and $QUEUE"; exit 0; fi
pid=
trap 'if [ -n "$pid" ]; then kill -TERM -- -$pid 2>/dev/null; fi; rm -f "$PIDF"; echo; echo "QUEUE STOPPED"; exit 130' INT TERM
touch "$RUNS/summary.txt" "$RUNS/pe/summary.txt"
shown_pe=$(wc -l < "$RUNS/pe/summary.txt"); shown_chip=$(wc -l < "$RUNS/summary.txt")
show_new() {
  local total
  total=$(wc -l < "$RUNS/pe/summary.txt")
  if [ "$total" -gt "$shown_pe" ]; then
    tail -n +"$((shown_pe + 1))" "$RUNS/pe/summary.txt" | while IFS= read -r l; do echo "[$(date +%H:%M)] done  $l"; done
    shown_pe=$total
  fi
  total=$(wc -l < "$RUNS/summary.txt")
  if [ "$total" -gt "$shown_chip" ]; then
    tail -n +"$((shown_chip + 1))" "$RUNS/summary.txt" | while IFS= read -r l; do echo "[$(date +%H:%M)] done  CHIP $l"; done
    shown_chip=$total
  fi
}
set -m
( cd "$REPO/build/caddy" && exec dc_shell-t -64bit -x "source $driver" < /dev/null > "$log" 2>&1 ) &
pid=$!
set +m
echo "$pid" > "$PIDF"
while kill -0 $pid 2>/dev/null; do show_new; sleep 10; done
wait $pid 2>/dev/null
rm -f "$PIDF"
show_new
echo "QUEUE DONE"
