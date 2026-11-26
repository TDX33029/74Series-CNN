#!/bin/bash
# Gate-level simulation of 9 corrupted images (3 error classes x 3 seeds).
# Hardware dumps are compared to the numpy reference in corrupt_ws/x28s/vectors.
export PATH="/c/intelFPGA/18.0/modelsim_ase/win32aloem:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
WBASE="$(cd "$HERE" && pwd -W)/corrupt_ws/x28s/"
cd "$HERE" || exit 1
echo "WBASE=$WBASE"
: > corrupt_sim_status.txt
for k in 20 21 22 23 24 25 26 27 28; do
  d=corrupt_v$k
  rm -rf "$d"
  mkdir -p "$d"
  cp -r rtl_eda/init "$d/init"
  (
    cd "$d" || exit 1
    vlib work > vlib.log 2>&1
    vlog -sv -work work ../rtl_eda/models_eda.v ../rtl_eda/cnn74_top_eda.v ../rtl_eda/tb_numeric.v > vlog.log 2>&1
    if [ $? -ne 0 ]; then echo "v$k compile FAILED" >> ../corrupt_sim_status.txt; exit 1; fi
    vsim -c -voptargs="+acc" work.tb_numeric "+nvec=1" "+vfirst=$k" \
         "+wbase=$WBASE" -do "run -all; quit -f" > sim.log 2>&1
    echo "v$k exit=$?" >> ../corrupt_sim_status.txt
  ) &
done
wait
echo "=== CORRUPT RUNS DONE ==="
cat corrupt_sim_status.txt
