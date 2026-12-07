// Diagnostic: is the C1 datapath actually clocked, and is DATA a real value?
//
// Instantiates the full DUT but ONLY drives what matters, then watches:
//   CLK          -- must toggle at 8 MHz (125 ns period)
//   DATA0        -- the shared 8-bit bus feeding every 574's D input
//   U38.q        -- the A0 register
//   A0_0         -- what that register puts on the net
// If CLK toggles and DATA0 is z, the bus has no driver at this point in time.
`timescale 1ns/1ps
module diag3;

  reg RESET_RAW = 1'b1;
  reg START_RAW = 1'b0;
  reg LOAD_EN   = 1'b0;
  reg H_LOAD_nOE = 1'b1;
  reg H_LOAD_nWE = 1'b1;
  reg MODEL_DONE_N = 1'b1;
  reg IMAGE_DONE_N = 1'b1;

  cnn74_top dut (
    .RESET_RAW(RESET_RAW), .START_RAW(START_RAW), .LOAD_EN(LOAD_EN),
    .H_LOAD_nOE(H_LOAD_nOE), .H_LOAD_nWE(H_LOAD_nWE),
    .MODEL_DONE_N(MODEL_DONE_N), .IMAGE_DONE_N(IMAGE_DONE_N)
  );

  integer clk_edges = 0;
  always @(posedge dut.CLK) clk_edges = clk_edges + 1;

  initial begin
    #1000 RESET_RAW = 1'b0;
    #2000000;
    $display("=== after 2 us ===");
    $display("CLK edges seen   = %0d", clk_edges);
    $display("CLK              = %b", dut.CLK);
    $display("OSC_OUT          = %b", dut.B12_S10_TOP_IO_OSC_OUT);
    $display("DATA0            = %b", dut.DATA0);
    $display("U38.p11 (CP)     = %b", dut.B04R_CONV1_3_U38.p11);
    $display("U38.q            = %b", dut.B04R_CONV1_3_U38.q);
    $display("U38.d            = %b", dut.B04R_CONV1_3_U38.d);
    $display("A0_0 net         = %b", dut._B04_S07_Conv1_C1_A0_0);
    $display("RESET_N          = %b", dut.RESET_N);
    $finish;
  end
endmodule
