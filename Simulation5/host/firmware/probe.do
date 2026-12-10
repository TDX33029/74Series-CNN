run 500000 ns
echo "--- state ---"
examine /tb_argmax/dut/st /tb_argmax/dut/crc /tb_argmax/dut/nn /tb_argmax/dut/widx /tb_argmax/dut/byte_i
examine -radix decimal /tb_argmax/dut/lg[0] /tb_argmax/dut/lg[1] /tb_argmax/dut/nlg
examine /tb_argmax/dut/scanning /tb_argmax/dut/best_i /tb_argmax/dut/rep_valid
quit -f
