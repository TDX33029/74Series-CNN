when -label b1 {/tb_argmax/dut/valid} { echo "valid b=0x[rx_data]" ; if {[examine -radix hex /tb_argmax/dut/rx_data] eq "0"} {} }
run 200000 ns
