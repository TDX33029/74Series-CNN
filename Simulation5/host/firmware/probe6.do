onbreak {resume}
when -label v {/tb_argmax/dut/rx_valid == 1} {
  echo "VALID $now val=(examine -radix hex /tb_argmax/dut/rx_data) st=(examine -radix hex /tb_argmax/dut/st)"
}
run 400 us
quit -f
