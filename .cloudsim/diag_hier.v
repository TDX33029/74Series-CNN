// Verify whether iverilog propagates a hierarchical reference through a
// continuous assignment the same way ModelSim does.
//
// TB does:   wire [7:0] ALW = {dut._X_LAT7, ... dut._X_LAT0};
// If iverilog fails to re-trigger that assignment when the *internal* net
// changes, ALW would latch an early (z) value while dut._X_LAT0 itself is 0.
`timescale 1ns/1ps
module diag2;

  cnn74_top dut ();

  // exactly the same construct the real testbench uses
  wire [7:0] ALW = {dut._B04_S07_Conv1_C1_A_LAT7,
                    dut._B04_S07_Conv1_C1_A_LAT6,
                    dut._B04_S07_Conv1_C1_A_LAT5,
                    dut._B04_S07_Conv1_C1_A_LAT4,
                    dut._B04_S07_Conv1_C1_A_LAT3,
                    dut._B04_S07_Conv1_C1_A_LAT2,
                    dut._B04_S07_Conv1_C1_A_LAT1,
                    dut._B04_S07_Conv1_C1_A_LAT0};

  initial begin
    #100000;
    $display("=== direct hierarchical read ===");
    $display("A_LAT0 = %b", dut._B04_S07_Conv1_C1_A_LAT0);
    $display("A_LAT7 = %b", dut._B04_S07_Conv1_C1_A_LAT7);
    $display("=== through the continuous assign (what the TB sees) ===");
    $display("ALW    = %b", ALW);
    #100000;
    $display("=== again after another 100 ns ===");
    $display("A_LAT0 = %b   ALW = %b", dut._B04_S07_Conv1_C1_A_LAT0, ALW);
    $finish;
  end
endmodule
