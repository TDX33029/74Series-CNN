run 200 us
echo "A: st byte_i widx sh"
examine -radix dec /tb_argmax/dut/st
examine -radix dec /tb_argmax/dut/byte_i
examine -radix dec /tb_argmax/dut/widx
examine -radix hex /tb_argmax/dut/sh
run 100 us
echo "B:"
examine -radix dec /tb_argmax/dut/st /tb_argmax/dut/byte_i /tb_argmax/dut/widx
quit -f
