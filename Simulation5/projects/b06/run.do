; B06 group (strict netlist) -- head-less run
vlib work
vlog -work work  \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/b06_dut.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/tb/tb_b06.v"
vsim -c -work work tb_b06_dut
run -all
quit -f
