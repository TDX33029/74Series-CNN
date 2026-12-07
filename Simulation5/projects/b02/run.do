; B02 group (strict netlist) -- head-less run
vlib work
vlog -work work  \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/b02_dut.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/tb/tb_b02.v"
vsim -c -work work tb_b02_dut
run -all
quit -f
