; B03 group (strict netlist) -- head-less run
vlib work
vlog -work work  \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/b03_dut.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/tb/tb_b03.v"
vsim -c -work work tb_b03_dut
run -all
quit -f
