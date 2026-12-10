when {/tb_argmax/dut/rx_valid} {
  echo "t=[expr {$now/1000}]ns valid=1 data=[examine -radix hex /tb_argmax/dut/rx_data] st=[examine -radix hex /tb_argmax/dut/st]"
}
run 400 us
quit -f
