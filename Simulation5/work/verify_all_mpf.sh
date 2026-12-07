#!/bin/bash
# Create the work library and verify every generated .mpf really compiles.
# Serial on purpose: CPU must stay under 30% (user requirement 2026-12-06).
set -uo pipefail

MS=/c/intelFPGA/18.0/modelsim_ase/win32aloem
export PATH="$MS:$PATH"
SIM5="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SIM5" || exit 1

OUT=work/mpf_verify.txt
: > "$OUT"
fail=0

printf "%-6s %-14s %s\n" group compiles status | tee -a "$OUT"
for g in b01 b02 b03 b04 b05 b06 b07 b08 b09 b10 b11 b12 joint; do
  d="projects/$g"
  [ -d "$d" ] || { printf "%-6s %-14s %s\n" "$g" - MISSING | tee -a "$OUT"; fail=$((fail+1)); continue; }
  ( cd "$d" || exit 1
    rm -rf work
    vlib work > /dev/null 2>&1
    timeout 600 vsim -c -do "project open $g.mpf; project compileall; quit -f" \
        > compile_mpf.log 2>&1
    rc=$?
    line=$(grep -oE "[0-9]+ compiles, [0-9]+ failed" compile_mpf.log | tail -1)
    errs=$(grep -cE "^\# \*\* Error" compile_mpf.log)
    echo "$g|$rc|$line|$errs"
  ) > /tmp/mpf_$g.txt
  IFS='|' read -r _ rc line errs < /tmp/mpf_$g.txt
  if [ "${rc:-1}" -eq 0 ] && [ "${errs:-9}" -eq 0 ]; then
    printf "%-6s %-14s %s\n" "$g" "${line:-?}" OK | tee -a "$OUT"
  else
    printf "%-6s %-14s %s\n" "$g" "${line:-?}" "FAIL rc=$rc errs=$errs" | tee -a "$OUT"
    fail=$((fail+1))
  fi
done

echo | tee -a "$OUT"
[ $fail -eq 0 ] && { echo "ALL PROJECTS COMPILE" | tee -a "$OUT"; exit 0; }
echo "$fail project(s) failed" | tee -a "$OUT"
exit 1
