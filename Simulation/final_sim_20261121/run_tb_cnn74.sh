#!/bin/bash
# Board-level structural / handshake testbench on the freshly exported EDA DUT.
export PATH="/c/intelFPGA/18.0/modelsim_ase/win32aloem:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/rtl_eda" || exit 1
rm -rf work
vlib work > vlib_cnn74.log 2>&1
vlog -sv -work work models_eda.v cnn74_top_eda.v tb_cnn74.v > vlog_cnn74.log 2>&1
if [ $? -ne 0 ]; then echo "COMPILE FAILED"; tail -30 vlog_cnn74.log; exit 1; fi
vsim -c -voptargs="+acc" work.tb_cnn74 -do "run -all; quit -f" > sim_cnn74.log 2>&1
echo "VSIM EXIT=$?"
grep -E 'TB RESULT|DONE=|no error|ERROR' sim_cnn74.log | tail -12
