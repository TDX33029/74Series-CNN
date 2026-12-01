from pathlib import Path
p = Path(r'D:\Document\tempPrj\74Series-CNN\Simulation3\sim_current\rtl_eda\tb_probe.v')
s = p.read_text(encoding='utf-8', errors='ignore')
if 'C2_START' not in s:
    s = s.replace('  integer cyc;', '''  always @(posedge dut.P1_DONE) $display("[PROBE] P1_DONE t=%0t", $time);
  always @(posedge dut.C2_START) $display("[PROBE] C2_START t=%0t", $time);
  always @(posedge dut.C2_DONE) $display("[PROBE] C2_DONE t=%0t", $time);
  always @(posedge dut.C2_BUSY) $display("[PROBE] C2_BUSY t=%0t", $time);

  integer cyc;''')
    s = s.replace('c1=%b c1s=%b c1rq=%b', 'c1=%b c1s=%b c1rq=%b c2=%b c2s=%b c2b=%b')
    s = s.replace('BUSY, dut.C1_BUSY, dut.C1_START, dut.C1_REQ_START,',
                  'BUSY, dut.C1_BUSY, dut.C1_START, dut.C1_REQ_START, dut.C2_BUSY, dut.C2_START, dut.C2_BUSY,')
    p.write_text(s, encoding='utf-8')
    print('patched')
else:
    print('already patched')
