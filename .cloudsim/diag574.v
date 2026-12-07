// Diagnostic testbench: watch the actual 74HCT574 that drives C1 A_LAT.
//
// The DUT has no external clock pin -- the oscillator can on the board drives
// it.  So we instantiate with no connections at all and just let it run, then
// probe the 574's internals to tell apart:
//   (a) register never loads         -> q stays 00, outputs 00
//   (b) register loads, OE forced 1  -> outputs z
//   (c) register DATA input is z     -> q becomes z after the clock
`timescale 1ns/1ps
module diag;

  cnn74_top dut ();

  initial begin
    // RESET_RAW / START_RAW are inputs; with them floating the supervisor may
    // never leave reset, but the 574's OE is a constant 0 so its outputs must
    // still be defined.  That alone separates (a)/(b) from (c).
    #200000;
    $display("=== after 200 ns ===");
    $display("U58.p1 (OE)  = %b", dut.B04R_CONV1_3_U58.p1);
    $display("U58.p11 (CP) = %b", dut.B04R_CONV1_3_U58.p11);
    $display("U58.q        = %b", dut.B04R_CONV1_3_U58.q);
    $display("U58.d        = %b", dut.B04R_CONV1_3_U58.d);
    $display("A_LAT[0]     = %b", dut._B04_S07_Conv1_C1_A_LAT0);
    $display("A_LAT[7]     = %b", dut._B04_S07_Conv1_C1_A_LAT7);
    $display("DATA0        = %b", dut.DATA0);
    $finish;
  end
endmodule
