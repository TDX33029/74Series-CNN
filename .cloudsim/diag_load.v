// Follow the load path: H_D -> LOAD_DATA -> MEM_D -> DATA.
// Print every bi-directional 245 in that chain plus its direction/enable, so we
// can see which stage stops propagating.
`timescale 1ns/1ps
module diag10;

  reg RESET_RAW = 1'b1;
  reg H_LOAD_nOE = 1'b1;
  reg H_LOAD_nWE = 1'b1;
  reg LOAD_EN = 1'b0;
  reg [4:0] H_MEM_SEL = 5'b00000;
  reg [15:0] H_A = 16'h0000;
  reg [7:0]  H_D_DRIVE = 8'hA5;
  reg H_D_OE = 1'b0;                 // drive H_D ourselves

  wire [7:0] H_D;

  cnn74_top dut (
    .RESET_RAW(RESET_RAW),
    .H_LOAD_nOE(H_LOAD_nOE), .H_LOAD_nWE(H_LOAD_nWE),
    .LOAD_EN(LOAD_EN),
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

  assign H_D = H_D_OE ? H_D_DRIVE : 8'hzz;

  task report;
    begin
      $display("  H_D          = %b", H_D);
      $display("  U10003 p1/p19= %b / %b   (DIR / ~CE)", dut.B12A_HOSTIO_b2_U10003.p1, dut.B12A_HOSTIO_b2_U10003.p19);
      $display("  LOAD_DATA    = %b", dut.LOAD_DATA0 === 1'bz ? 1'bz : {dut.LOAD_DATA7,dut.LOAD_DATA6,dut.LOAD_DATA5,dut.LOAD_DATA4,dut.LOAD_DATA3,dut.LOAD_DATA2,dut.LOAD_DATA1,dut.LOAD_DATA0});
      $display("  U4029 p1/p19 = %b / %b   (DIR / ~CE)", dut.B03A_MEMORY_b8_U4029.p1, dut.B03A_MEMORY_b8_U4029.p19);
      $display("  MEM_D        = %b", {dut._B03_S04_Memories_MEM_D7,dut._B03_S04_Memories_MEM_D6,dut._B03_S04_Memories_MEM_D5,dut._B03_S04_Memories_MEM_D4,dut._B03_S04_Memories_MEM_D3,dut._B03_S04_Memories_MEM_D2,dut._B03_S04_Memories_MEM_D1,dut._B03_S04_Memories_MEM_D0});
      $display("  U4028 p1/p19 = %b / %b   (DIR / ~CE)", dut.B03A_MEMORY_b1_U4028.p1, dut.B03A_MEMORY_b1_U4028.p19);
      $display("  DATA         = %b", {dut.DATA7,dut.DATA6,dut.DATA5,dut.DATA4,dut.DATA3,dut.DATA2,dut.DATA1,dut.DATA0});
    end
  endtask

  initial begin
    #1000 RESET_RAW = 1'b0;
    #1000;
    $display("=== idle, nothing driving H_D ===");
    report;
    H_D_OE = 1'b1;
    #1000;
    $display("=== testbench drives H_D = A5 ===");
    report;
    $finish;
  end
endmodule
