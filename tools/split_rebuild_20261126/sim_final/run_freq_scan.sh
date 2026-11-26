#!/bin/bash
# Clock frequency scan: 32k / 100k / 500k / 1M / 2M Hz.
# Each point runs the full board-level handshake TB (tb_cnn74) and one
# numeric vector (vector 0).  This is a ZERO-DELAY functional simulation:
# the sweep verifies protocol/FSM stability across different clock periods,
# not setup/hold timing closure.
export PATH="/c/intelFPGA/18.0/modelsim_ase/win32aloem:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
WBASE="$(cd "$HERE/../.." && pwd -W)/weights/x28s/"
cd "$HERE" || exit 1
: > freq_scan_summary.txt
for f in 32000 100000 500000 1000000 2000000; do
  d="freq_scan/f$f"
  echo "=== $f Hz ==="
  (
    cd "$d" || exit 1
    rm -rf work
    mkdir -p init
    cp -r ../../rtl_eda/init/. init/
    vlib work > vlib.log 2>&1
    vlog -sv -work work ../../rtl_eda/models_eda.v ../../rtl_eda/cnn74_top_eda.v \
         tb_cnn74.v tb_numeric.v > vlog.log 2>&1
    if [ $? -ne 0 ]; then echo "$f COMPILE_FAIL" >> ../../freq_scan_summary.txt; exit 1; fi
    vsim -c -voptargs="+acc" work.tb_cnn74 -do "run -all; quit -f" > sim_cnn74.log 2>&1
    cnn=$(grep -c 'TB RESULT: PASS' sim_cnn74.log)
    dn=$(grep -c 'run finished: DONE=1 ERROR=0' sim_cnn74.log)
    vsim -c -voptargs="+acc" work.tb_numeric "+nvec=1" "+vfirst=0" \
         "+wbase=$WBASE" -do "run -all; quit -f" > sim_num.log 2>&1
    num=$(grep -c 'TB RESULT: PASS' sim_num.log)
    printf "%8s Hz  tb_cnn74_PASS=%s  DONE1_ERR0=%s  numeric_PASS=%s\n" \
           "$f" "$cnn" "$dn" "$num" >> ../../freq_scan_summary.txt
  )
done
echo "=== SUMMARY ==="
cat freq_scan_summary.txt
