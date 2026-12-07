; B12 group (strict netlist) -- head-less run
vlib work
vlog -work work  \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/b12_dut.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/tb/tb_b12.v"
vsim -c -work work tb_b12_dut
run -all
quit -f
