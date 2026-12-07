// After the testbench loads the weights, can we read one back?
// This isolates: init ROM / weight load / memory read path -- independent of
// the CNN control logic.
`timescale 1ns/1ps
module diag9;

  reg RESET_RAW = 1'b1;
  reg H_LOAD_nOE = 1'b1;
  reg H_LOAD_nWE = 1'b1;
  reg [4:0] H_MEM_SEL = 5'b01000;     // W_CONV1
  reg [15:0] H_A = 16'h0000;
  wire [7:0] H_D;

  cnn74_top dut (
    .RESET_RAW(RESET_RAW),
    .H_LOAD_nOE(H_LOAD_nOE), .H_LOAD_nWE(H_LOAD_nWE),
    .H_MEM_SEL0(H_MEM_SEL[0]), .H_MEM_SEL1(H_MEM_SEL[1]),
    .H_MEM_SEL2(H_MEM_SEL[2]), .H_MEM_SEL3(H_MEM_SEL[3]),
    .H_MEM_SEL4(H_MEM_SEL[4]),
    .H_A0(H_A[0]), .H_A1(H_A[1]), .H_A2(H_A[2]), .H_A3(H_A[3]),
    .H_A4(H_A[4]), .H_A5(H_A[5]), .H_A6(H_A[6]), .H_A7(H_A[7]),
    .H_A8(H_A[8]), .H_A9(H_A[9]), .H_A10(H_A[10]), .H_A11(H_A[11]),
    .H_A12(H_A[12]), .H_A13(H_A[13]), .H_A14(H_A[14]), .H_A15(H_A[15]),
    .H_D0(H_D[0]), .H_D1(H_D[1]), .H_D2(H_D[2]), .H_D3(H_D[3]),
    .H_D4(H_D[4]), .H_D5(H_D[5]), .H_D6(H_D[6]), .H_D7(H_D[7])
  );

  pullup pu0(H_D[0]); pullup pu1(H_D[1]); pullup pu2(H_D[2]);
  pullup pu3(H_D[3]); pullup pu4(H_D[4]); pullup pu5(H_D[5]);
  pullup pu6(H_D[6]); pullup pu7(H_D[7]);

  initial begin
    #1000 RESET_RAW = 1'b0;
    #1000;
    $display("=== after reset released ===");
    $display("DATA0..7 = %b", dut.DATA0 === 1'bz ? 1'bz : dut.DATA0);
    $display("RAW DATA = %b%b%b%b%b%b%b%b",
             dut.DATA7, dut.DATA6, dut.DATA5, dut.DATA4,
             dut.DATA3, dut.DATA2, dut.DATA1, dut.DATA0);
    $display("MEM_D0..7 raw = %b%b%b%b%b%b%b%b",
             dut._B03_S04_Memories_MEM_D7, dut._B03_S04_Memories_MEM_D6,
             dut._B03_S04_Memories_MEM_D5, dut._B03_S04_Memories_MEM_D4,
             dut._B03_S04_Memories_MEM_D3, dut._B03_S04_Memories_MEM_D2,
             dut._B03_S04_Memories_MEM_D1, dut._B03_S04_Memories_MEM_D0);
    $display("READ_DIR   = %b", dut._B03_S04_Memories_READ_DIR);
    $display("LOAD_EN_I  = %b", dut._B03_S04_Memories_LOAD_EN_I);
    $display("=== ROM content check: lut_lo.hex word 0 ===");
    $display("B03A_MEMORY_b2_U4014.mem[0] = %02h", dut.B03A_MEMORY_b2_U4014.mem[0]);
    $finish;
  end
endmodule
