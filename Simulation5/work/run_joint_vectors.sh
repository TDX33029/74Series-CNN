#!/bin/bash
# Run the joint 16-vector regression, ONE vector at a time, with a hard
# single-instance guard.
#
# Why this file exists in this shape:
#   * ModelSim is a native Windows exe; Git-Bash hands it POSIX "/d/..." paths
#     that it cannot open.  $readmemh then fails SILENTLY and every layer comes
#     out as 00 (AGENTS.md K154).  Hence win_path().
#   * `vsim -c -do "vsim ..."` starts a CHILD vsimk that does not die on
#     `quit -f`, so consecutive vectors overlap and two simulations compete for
#     CPU (violating the 30% ceiling).  Hence we pass the top-level unit
#     straight to vsim, with -do containing only run/quit.
#   * Two copies of this script must never run at once.  Hence the pid file.
#
# Usage:
#   bash work/run_joint_vectors.sh            # all 16
#   bash work/run_joint_vectors.sh 0 1 2      # selected vectors
set -uo pipefail

MS=/c/intelFPGA/18.0/modelsim_ase/win32aloem
export PATH="$MS:$PATH"

SIM5="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$SIM5/.." && pwd)"
PROJ="$SIM5/projects/joint"
LIB_POSIX="$PROJ/work"
INITSRC="$ROOT/Simulation4/rtl_eda/init"
OUT="$SIM5/work/joint_vectors.txt"
PIDF="$SIM5/work/joint_vectors.pid"

# ---- single-instance guard ------------------------------------------------
if [ -f "$PIDF" ]; then
  old=$(cat "$PIDF" 2>/dev/null || echo 0)
  if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then
    echo "!! another run_joint_vectors.sh is alive (pid $old) -- refusing to start" >&2
    exit 5
  fi
  rm -f "$PIDF"
fi
echo $$ > "$PIDF"
trap 'rm -f "$PIDF"' EXIT INT TERM

# ---- Windows path conversion ---------------------------------------------
# ModelSim cannot open "/d/..." ; convert to "D:/...".
win_path() { echo "$1" | sed -E 's|^/([a-zA-Z])/|\U\1:/|'; }
WB_WIN="$(win_path "$ROOT/weights/x28s")/"
LIB_WIN="$(win_path "$LIB_POSIX")"
echo "[paths] wbase=$WB_WIN"
echo "[paths] lib=$LIB_WIN"

[ -f "$OUT" ] || printf "%-4s %-8s %-8s %s\n" vec result elapsed dump > "$OUT"

if [ $# -gt 0 ]; then
  VECTORS="$*"
else
  VECTORS=$(seq 0 15)
fi

fail=0
for v in $VECTORS; do
  run="$PROJ/run_v$v"
  mkdir -p "$run"

  # K141c: init/ must sit beside the run directory
  if [ ! -d "$run/init" ]; then
    cp -r "$INITSRC" "$run/init" || { echo "v$v init copy failed" >&2; fail=$((fail+1)); continue; }
  fi
  n=$(ls "$run/init" | wc -l)
  if [ "$n" -ne 12 ]; then
    printf "%-4s %-8s %-8s %s\n" "$v" INITFAIL "$n/12" - | tee -a "$OUT"
    fail=$((fail+1)); continue
  fi

  # -do holds only run/quit: the design is named on the vsim command line, so
  # no child simulator is spawned and the process really exits each iteration.
  cat > "$run/run.do" <<EOF
run -all
quit -f
EOF

  (
    cd "$run" || exit 1
    vmap work "$LIB_WIN" > /dev/null 2>&1
    rm -f sim.log dump_*.hex
    start=$(date +%s)
    timeout 3600 vsim -c -do run.do tb_numeric \
        +nvec=1 "+vfirst=$v" "+wbase=$WB_WIN" > sim.log 2>&1
    rc=$?
    end=$(date +%s)
    echo "$rc $((end-start)) $(ls dump_*.hex 2>/dev/null | wc -l)"
  ) > "/tmp/jv_$v.txt"

  read -r rc secs ndumps < "/tmp/jv_$v.txt"
  res=$(grep -oE "VECTOR $v: (PASS|FAIL)" "$run/sim.log" 2>/dev/null | tail -1 | sed 's/.*: //')
  [ -z "$res" ] && res="NO-RESULT"
  [ "$rc" = "124" ] && res="TIMEOUT"

  # a run whose $readmemh failed is not a result at all
  if grep -q "Failed to open readmem" "$run/sim.log" 2>/dev/null; then
    res="READMEM-FAIL"
  fi
  if grep -q "^FATAL: cannot open memory file" "$run/sim.log" 2>/dev/null; then
    res="READMEM-FATAL"
  fi

  printf "%-4s %-13s %-8ss %s\n" "$v" "$res" "$secs" "$ndumps" | tee -a "$OUT"
  echo "[progress] v$v $res ${secs}s dumps=$ndumps" >&2
  [ "$res" = "PASS" ] || fail=$((fail+1))
done

echo
if [ $fail -eq 0 ]; then
  echo "ALL VECTORS PASS"
  exit 0
fi
echo "$fail vector(s) did not pass"
exit 1
