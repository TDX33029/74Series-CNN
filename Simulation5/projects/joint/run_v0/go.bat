@echo off
set PATH=C:\intelFPGA\18.0\modelsim_ase\win32aloem;%PATH%
cd /d D:\Document\tempPrj\74Series-CNN\Simulation5\projects\joint\run_v0
vsim -c -work D:\Document\tempPrj\74Series-CNN\Simulation5\projects\joint\work -do "run -all; quit -f" tb_numeric +nvec=1 +vfirst=0 +wbase=D:/Document/tempPrj/74Series-CNN/weights/x28s/ > sim_v0.log 2>&1
