run 3us
echo "=== POWER-ON STATE @3us ==="
echo "RESULT3..0 = {RESULT3 RESULT2 RESULT1 RESULT0}"
examine -radix binary /tb_numeric/dut/RESULT3
examine -radix binary /tb_numeric/dut/RESULT2
examine -radix binary /tb_numeric/dut/RESULT1
examine -radix binary /tb_numeric/dut/RESULT0
examine -radix binary /tb_numeric/dut/BUSY
examine -radix binary /tb_numeric/dut/DONE
examine -radix binary /tb_numeric/dut/ERROR
echo "=== RESET_N ==="
examine -radix binary /tb_numeric/dut/RESET_N
quit -f
