// Isolate the one construct difference: does iverilog correctly evaluate a
// concatenation of hierarchical single-bit nets inside a continuous assign?
//
// The real testbench does:
//     wire [7:0] ALW = {dut._X_LAT7, ..., dut._X_LAT0};
// and then reads ALW.  My earlier probes read each bit separately and got 0.
`timescale 1ns/1ps
module diag4;

  cnn74_top dut ();

  // (1) concatenation of hierarchical bits  -- what the TB uses
  wire [7:0] CAT = {dut._B04_S07_Conv1_C1_A_LAT7,
                    dut._B04_S07_Conv1_C1_A_LAT6,
                    dut._B04_S07_Conv1_C1_A_LAT5,
                    dut._B04_S07_Conv1_C1_A_LAT4,
                    dut._B04_S07_Conv1_C1_A_LAT3,
                    dut._B04_S07_Conv1_C1_A_LAT2,
                    dut._B04_S07_Conv1_C1_A_LAT1,
                    dut._B04_S07_Conv1_C1_A_LAT0};

  // (2) same value built bit by bit from separate wires
  wire b7 = dut._B04_S07_Conv1_C1_A_LAT7;
  wire b6 = dut._B04_S07_Conv1_C1_A_LAT6;
  wire b5 = dut._B04_S07_Conv1_C1_A_LAT5;
  wire b4 = dut._B04_S07_Conv1_C1_A_LAT4;
  wire b3 = dut._B04_S07_Conv1_C1_A_LAT3;
  wire b2 = dut._B04_S07_Conv1_C1_A_LAT2;
  wire b1 = dut._B04_S07_Conv1_C1_A_LAT1;
  wire b0 = dut._B04_S07_Conv1_C1_A_LAT0;
  wire [7:0] SEP = {b7, b6, b5, b4, b3, b2, b1, b0};

  initial begin
    #200000;
    $display("bit-by-bit probe:");
    $display("  A_LAT7..0 individually = %b %b %b %b %b %b %b %b",
             b7, b6, b5, b4, b3, b2, b1, b0);
    $display("concatenation of hierarchical bits (TB style) = %b", CAT);
    $display("concatenation of local wires                    = %b", SEP);
    $finish;
  end
endmodule
