#!/bin/bash
cd "D:/Document/tempPrj/74Series-CNN/Simulation5/projects/joint/run_v0"
export PATH="/c/Program Files/Modelsim/win64:$PATH"
export MGLS_LICENSE_FILE="C:/Program Files/Modelsim/win64/LICENSE.TXT"
vsim -c -do run16.do > sim16.log 2>&1
echo "EXIT=$?" >> sim16.log
