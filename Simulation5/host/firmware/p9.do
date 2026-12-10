when -label d {/tb_argmax/dut/st == 3} {
  echo "DATA byte_i=(examine -radix dec /tb_argmax/dut/byte_i) widx=(examine -radix dec /tb_argmax/dut/widx) sh=(examine -radix hex /tb_argmax/dut/sh)"
}
run 400 us
quit -f
