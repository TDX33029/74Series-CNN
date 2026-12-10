run 30000 ns
echo "--- 30us: rx line + rx_fsm ---"
examine /tb_argmax/rx /tb_argmax/dut/rx_valid /tb_argmax/dut/rx_data
examine /tb_argmax/dut/u_rx/st /tb_argmax/dut/u_rx/cnt /tb_argmax/dut/u_rx/bitn
run 30000 ns
echo "--- 60us ---"
examine /tb_argmax/dut/u_rx/st /tb_argmax/dut/u_rx/cnt /tb_argmax/dut/u_rx/bitn
examine -radix hex /tb_argmax/dut/u_rx/sh /tb_argmax/dut/rx_data
quit -f
