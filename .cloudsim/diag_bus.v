// Observe every 74HCT574 that drives the shared DATA bus, at the exact moment
// the testbench samples it.  Goal: find which ones are driving a defined value
// and which ones are driving z, so we know whether iverilog is seeing a
// genuine multi-driver conflict or something else.
`timescale 1ns/1ps
module diag6;

  reg RESET_RAW = 1'b1;
  reg START_RAW = 1'b0;

  cnn74_top dut (.RESET_RAW(RESET_RAW), .START_RAW(START_RAW));

  task show574;
    input [8*28-1:0] name;
    input [7:0] q;
    input oe;
    begin
      $display("  %0s OE=%b q=%b", name, oe, q);
    end
  endtask

  initial begin
    #1000 RESET_RAW = 1'b0;
    // wait ~1 us so the board has seen many clocks
    #1000000;
    $display("=== all 574s that share DATA[7:0] ===");
    show574("B04R_CONV1_3_U58       ", dut.B04R_CONV1_3_U58.q,
            dut.B04R_CONV1_3_U58.p1);
    show574("B06A_CONV2_b3_U8052    ", dut.B06A_CONV2_b3_U8052.q,
            dut.B06A_CONV2_b3_U8052.p1);
    show574("B06A_CONV2_b3_U8053    ", dut.B06A_CONV2_b3_U8053.q,
            dut.B06A_CONV2_b3_U8053.p1);
    show574("B08A_FC1_b4_U9037      ", dut.B08A_FC1_b4_U9037.q,
            dut.B08A_FC1_b4_U9037.p1);
    show574("B08A_FC1_b4_U9038      ", dut.B08A_FC1_b4_U9038.q,
            dut.B08A_FC1_b4_U9038.p1);
    show574("B09A_FC2_b3_U9237      ", dut.B09A_FC2_b3_U9237.q,
            dut.B09A_FC2_b3_U9237.p1);
    show574("B09A_FC2_b3_U9238      ", dut.B09A_FC2_b3_U9238.q,
            dut.B09A_FC2_b3_U9238.p1);
    show574("B10A_ARGMAX_b1_U13202  ", dut.B10A_ARGMAX_b1_U13202.q,
            dut.B10A_ARGMAX_b1_U13202.p1);
    show574("B10A_ARGMAX_b3_U13201  ", dut.B10A_ARGMAX_b3_U13201.q,
            dut.B10A_ARGMAX_b3_U13201.p1);
    show574("B10A_ARGMAX_b4_U13203  ", dut.B10A_ARGMAX_b4_U13203.q,
            dut.B10A_ARGMAX_b4_U13203.p1);
    show574("B10A_ARGMAX_b4_U13204  ", dut.B10A_ARGMAX_b4_U13204.q,
            dut.B10A_ARGMAX_b4_U13204.p1);
    $display("--- resulting bus ---");
    $display("  DATA0..7 = %b%b%b%b%b%b%b%b",
             dut.DATA7, dut.DATA6, dut.DATA5, dut.DATA4,
             dut.DATA3, dut.DATA2, dut.DATA1, dut.DATA0);
    $finish;
  end
endmodule
