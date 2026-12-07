#!/bin/bash
# Run all 12 group simulations serially in ModelSim (CPU < 30%: one vsim at a time).
# Each result is written to work/group_sim_results.txt and shown on stdout.
set -uo pipefail

MS=/c/intelFPGA/18.0/modelsim_ase/win32aloem
export PATH="$MS:$PATH"
cd "$(dirname "$0")/.." || exit 1

OUT=work/group_sim_results.txt
: > "$OUT"

printf "%-5s %-10s %s\n" group result note | tee -a "$OUT"
printf "%-5s %-10s %s\n" ----- ------ ---- | tee -a "$OUT"

fail=0
for g in b01 b02 b03 b04 b05 b06 b07 b08 b09 b10 b11 b12; do
  dut="rtl/${g}_dut.v"
  tb="tb/tb_${g}.v"
  [ -f "$dut" ] || { printf "%-5s %-10s %s\n" "$g" MISSING "$dut" | tee -a "$OUT"; fail=$((fail+1)); continue; }

  vlog -work work_lib "$dut" "$tb" > "work/vlog_${g}.log" 2>&1
  if [ $? -ne 0 ]; then
    printf "%-5s %-10s %s\n" "$g" COMPILE-FAIL "see work/vlog_${g}.log" | tee -a "$OUT"
    fail=$((fail+1)); continue
  fi

  timeout 600 vsim -c -work work_lib -do "run -all; quit -f" "tb_${g}_dut" \
      > "work/sim_${g}.log" 2>&1
  rc=$?

  res=$(grep -E "RESULT: (PASS|FAIL)" "work/sim_${g}.log" | tail -1 \
        | sed 's/.*RESULT: //; s/ ===.*//')
  xb=$(grep -oE "X outputs after reset: [0-9]+" "work/sim_${g}.log" | tail -1 | awk '{print $NF}')
  xa=$(grep -oE "X outputs after stimulus: [0-9]+" "work/sim_${g}.log" | tail -1 | awk '{print $NF}')
  live=$(grep -c "PASS T3: outputs are live" "work/sim_${g}.log")

  if [ -z "$res" ]; then
    res="NO-RESULT"
    [ $rc -eq 124 ] && res="TIMEOUT"
  fi
  [ "$res" = "PASS" ] || fail=$((fail+1))
  printf "%-5s %-10s X %s->%s  live=%s\n" "$g" "$res" "${xb:-?}" "${xa:-?}" "$live" | tee -a "$OUT"
done

echo | tee -a "$OUT"
if [ $fail -eq 0 ]; then
  echo "ALL 12 GROUPS PASS" | tee -a "$OUT"
  exit 0
fi
echo "$fail group(s) did not pass" | tee -a "$OUT"
exit 1
