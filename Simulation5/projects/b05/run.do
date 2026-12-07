; B05 group (strict netlist) -- head-less run
vlib work
vlog -work work  \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/b05_dut.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/tb/tb_b05.v"
vsim -c -work work tb_b05_dut
run -all
quit -f
