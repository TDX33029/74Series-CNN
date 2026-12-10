run 500 us
echo "=== after frame ==="
examine -radix hex /tb_argmax/dut/st /tb_argmax/dut/crc /tb_argmax/dut/nn /tb_argmax/dut/nlg
examine /tb_argmax/dut/have_frame /tb_argmax/dut/scanning /tb_argmax/dut/rep_go /tb_argmax/dut/rep_valid /tb_argmax/dut/tx_busy
examine -radix hex /tb_argmax/dut/cmd /tb_argmax/dut/rep_idx
quit -f
