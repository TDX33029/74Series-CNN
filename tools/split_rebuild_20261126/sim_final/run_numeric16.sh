#!/bin/bash
# 16-vector parallel numeric regression against the freshly exported EDA DUT.
# One vsim process per vector; dumps land in ./sim_vK/
export PATH="/c/intelFPGA/18.0/modelsim_ase/win32aloem:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE" || exit 1
# absolute weights path (sandbox copy lives deeper than final_sim_20261121)
WBASE="D:/Document/tempPrj/74Series-CNN/weights/x28s/"
echo "WBASE=$WBASE"
: > sim_par_status.txt
for k in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  d=sim_v$k
  rm -rf "$d"
  mkdir -p "$d"
  cp -r rtl_eda/init "$d/init"
  (
    cd "$d" || exit 1
    vlib work > vlib.log 2>&1
    vlog -sv -work work ../rtl_eda/models_eda.v ../rtl_eda/cnn74_top_eda.v ../rtl_eda/tb_numeric.v > vlog.log 2>&1
    if [ $? -ne 0 ]; then
      echo "v$k compile FAILED" >> ../sim_par_status.txt
      exit 1
    fi
    vsim -c -voptargs="+acc" work.tb_numeric "+nvec=1" "+vfirst=$k" \
         "+wbase=$WBASE" -do "run -all; quit -f" > sim.log 2>&1
    echo "v$k exit=$?" >> ../sim_par_status.txt
  ) &
done
wait
echo "=== ALL 16 PARALLEL RUNS DONE ==="
cat sim_par_status.txt
