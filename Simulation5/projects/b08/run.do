; B08 group (strict netlist) -- head-less run
vlib work
vlog -work work  \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/rtl/b08_dut.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation5/tb/tb_b08.v"
vsim -c -work work tb_b08_dut
run -all
quit -f
