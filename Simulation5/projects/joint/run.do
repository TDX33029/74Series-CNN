; 72-board joint system (B01..B12) -- head-less run
vlib work
vlog -work work -sv \
  "D:/Document/tempPrj/74Series-CNN/Simulation4/rtl_eda/models_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation4/rtl_eda/cnn74_top_eda.v" \
  "D:/Document/tempPrj/74Series-CNN/Simulation4/rtl_eda/tb_numeric_current.v"
vsim -c -work work tb_numeric
run -all
quit -f
