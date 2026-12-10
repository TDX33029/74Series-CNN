run 5000 us
echo "st nlg scan_n best best_i scanning rep_pend rep_valid rep_go tx_busy"
examine -radix dec /tb_argmax/dut/st /tb_argmax/dut/nlg /tb_argmax/dut/scan_n /tb_argmax/dut/best /tb_argmax/dut/best_i
examine -radix dec /tb_argmax/dut/scanning /tb_argmax/dut/rep_pend /tb_argmax/dut/rep_valid /tb_argmax/dut/rep_go /tb_argmax/dut/tx_busy
quit -f
