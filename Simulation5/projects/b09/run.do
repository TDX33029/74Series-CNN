; B09 group (strict netlist) -- head-less run
vlib work
vlog -work work  \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/b09_dut.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/tb/tb_b09.v"
vsim -c -work work tb_b09_dut
run -all
quit -f
