run 4500 us
echo "st nlg scan_n best_i scanning rep_go rep_valid tx_busy rep_step"
examine -radix dec /tb_argmax/dut/st /tb_argmax/dut/nlg /tb_argmax/dut/scan_n /tb_argmax/dut/best_i
examine -radix dec /tb_argmax/dut/scanning /tb_argmax/dut/rep_go /tb_argmax/dut/rep_valid /tb_argmax/dut/tx_busy /tb_argmax/dut/rep_step
quit -f
