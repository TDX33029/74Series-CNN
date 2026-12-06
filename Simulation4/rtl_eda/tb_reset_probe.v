// 最小复位链诊断: 只看 RESET_RAW -> RESET_RAW_H -> RESET_N 三级真值, 跑 2us 即停
`timescale 1ns/1ps
module tb_reset_probe;
  reg RESET_RAW, START_RAW, LOAD_EN, IMAGE_DONE_N, MODEL_DONE_N;
  reg [15:0] H_A; reg [4:0] H_MEM_SEL; reg H_LOAD_nOE, H_LOAD_nWE;
  wire CLK = dut.CLK;
  wire [7:0] H_Dx; assign H_Dx = 8'bz;
  wire BUSY, DONE, RESULT_VALID, ERROR, IMAGE_READY, MODEL_READY;
  wire R0,R1,R2,R3,E0,E1,E2,E3;
  cnn74_top dut (
    .H_A0(H_A[0]),.H_A1(H_A[1]),.H_A2(H_A[2]),.H_A3(H_A[3]),.H_A4(H_A[4]),.H_A5(H_A[5]),.H_A6(H_A[6]),.H_A7(H_A[7]),
    .H_A8(H_A[8]),.H_A9(H_A[9]),.H_A10(H_A[10]),.H_A11(H_A[11]),.H_A12(H_A[12]),.H_A13(H_A[13]),.H_A14(H_A[14]),.H_A15(H_A[15]),
    .H_D0(H_Dx[0]),.H_D1(H_Dx[1]),.H_D2(H_Dx[2]),.H_D3(H_Dx[3]),.H_D4(H_Dx[4]),.H_D5(H_Dx[5]),.H_D6(H_Dx[6]),.H_D7(H_Dx[7]),
    .H_MEM_SEL0(H_MEM_SEL[0]),.H_MEM_SEL1(H_MEM_SEL[1]),.H_MEM_SEL2(H_MEM_SEL[2]),.H_MEM_SEL3(H_MEM_SEL[3]),.H_MEM_SEL4(H_MEM_SEL[4]),
    .H_LOAD_nOE(H_LOAD_nOE),.H_LOAD_nWE(H_LOAD_nWE),.LOAD_EN(LOAD_EN),
    .START_RAW(START_RAW),.RESET_RAW(RESET_RAW),.IMAGE_DONE_N(IMAGE_DONE_N),.MODEL_DONE_N(MODEL_DONE_N),
    .BUSY(BUSY),.DONE(DONE),.RESULT_VALID(RESULT_VALID),.ERROR(ERROR),
    .RESULT0(R0),.RESULT1(R1),.RESULT2(R2),.RESULT3(R3),
    .ERROR_CODE0(E0),.ERROR_CODE1(E1),.ERROR_CODE2(E2),.ERROR_CODE3(E3),
    .IMAGE_READY(IMAGE_READY),.MODEL_READY(MODEL_READY));
  integer k;
  initial begin
    H_A=0; H_MEM_SEL=5'b11111; H_LOAD_nOE=1; H_LOAD_nWE=1; LOAD_EN=0;
    START_RAW=0; IMAGE_DONE_N=1; MODEL_DONE_N=1; RESET_RAW=1;
    for (k=0;k<12;k=k+1) begin
      #200 $display("P t=%0t RAW=%b H=%b RN=%b CLK=%b START=%b", $time, RESET_RAW, dut._B12_S10_Top_IO_RESET_RAW_H, dut.RESET_N, CLK, dut.START);
    end
    RESET_RAW=0; #300;
    $display("P t=%0t RAW=0 H=%b RN=%b", $time, dut._B12_S10_Top_IO_RESET_RAW_H, dut.RESET_N); #300;
    $display("P t=%0t RAW=0 H=%b RN=%b", $time, dut._B12_S10_Top_IO_RESET_RAW_H, dut.RESET_N);
    RESET_RAW=1; #300;
    $display("P t=%0t RAW=1 H=%b RN=%b CLK=%b START=%b", $time, dut._B12_S10_Top_IO_RESET_RAW_H, dut.RESET_N, CLK, dut.START); #300;
    $display("P t=%0t RAW=1 H=%b RN=%b CLK=%b START=%b", $time, dut._B12_S10_Top_IO_RESET_RAW_H, dut.RESET_N, CLK, dut.START);
    $finish;
  end
endmodule
