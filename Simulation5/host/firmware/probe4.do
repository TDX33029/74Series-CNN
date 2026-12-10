run 200 us
echo "st crc nn widx byte_i"
examine -radix hex /tb_argmax/dut/st /tb_argmax/dut/crc /tb_argmax/dut/nn /tb_argmax/dut/widx /tb_argmax/dut/byte_i
run 200 us
examine -radix hex /tb_argmax/dut/st /tb_argmax/dut/crc /tb_argmax/dut/nn /tb_argmax/dut/widx /tb_argmax/dut/byte_i
quit -f
