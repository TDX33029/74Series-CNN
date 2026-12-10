when -label t {/tb_argmax/dut/tx_start == 1} {
  echo "TX start at $now data=(examine -radix hex /tb_argmax/dut/tx_data) busy=(examine /tb_argmax/dut/tx_busy)"
}
run 600 us
quit -f
