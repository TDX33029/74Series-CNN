`timescale 1ns/1ps
module tb_probe_old;
  reg [15:0] H_A;
  reg H_LOAD_nOE, H_LOAD_nWE, LOAD_EN;
  reg [4:0] H_MEM_SEL;
  reg START_RAW, RESET_RAW, IMAGE_DONE_N, MODEL_DONE_N;
  reg [7:0] hd_val;
  reg hd_en;
  wire [7:0] H_D;
  wire BUSY, DONE, RESULT_VALID, ERROR;
  wire RESULT0, RESULT1, RESULT2, RESULT3;
  wire ERROR_CODE0, ERROR_CODE1, ERROR_CODE2, ERROR_CODE3;
  wire IMAGE_READY, MODEL_READY;

  assign H_D[0] = hd_en ? hd_val[0] : 1'bz;
  assign H_D[1] = hd_en ? hd_val[1] : 1'bz;
  assign H_D[2] = hd_en ? hd_val[2] : 1'bz;
  assign H_D[3] = hd_en ? hd_val[3] : 1'bz;
  assign H_D[4] = hd_en ? hd_val[4] : 1'bz;
  assign H_D[5] = hd_en ? hd_val[5] : 1'bz;
  assign H_D[6] = hd_en ? hd_val[6] : 1'bz;
  assign H_D[7] = hd_en ? hd_val[7] : 1'bz;

  cnn74_top_old dut (
    .H_A0(H_A[0]), .H_A1(H_A[1]), .H_A2(H_A[2]), .H_A3(H_A[3]),
    .H_A4(H_A[4]), .H_A5(H_A[5]), .H_A6(H_A[6]), .H_A7(H_A[7]),
    .H_A8(H_A[8]), .H_A9(H_A[9]), .H_A10(H_A[10]), .H_A11(H_A[11]),
    .H_A12(H_A[12]), .H_A13(H_A[13]), .H_A14(H_A[14]), .H_A15(H_A[15]),
    .H_MEM_SEL0(H_MEM_SEL[0]), .H_MEM_SEL1(H_MEM_SEL[1]),
    .H_MEM_SEL2(H_MEM_SEL[2]), .H_MEM_SEL3(H_MEM_SEL[3]),
    .H_MEM_SEL4(H_MEM_SEL[4]),
    .H_LOAD_nOE(H_LOAD_nOE), .H_LOAD_nWE(H_LOAD_nWE),
    .LOAD_EN(LOAD_EN),
    .START_RAW(START_RAW), .RESET_RAW(RESET_RAW),
    .IMAGE_DONE_N(IMAGE_DONE_N), .MODEL_DONE_N(MODEL_DONE_N),
    .H_D0(H_D[0]), .H_D1(H_D[1]), .H_D2(H_D[2]), .H_D3(H_D[3]),
    .H_D4(H_D[4]), .H_D5(H_D[5]), .H_D6(H_D[6]), .H_D7(H_D[7]),
    .BUSY(BUSY), .DONE(DONE), .RESULT_VALID(RESULT_VALID), .ERROR(ERROR),
    .RESULT0(RESULT0), .RESULT1(RESULT1), .RESULT2(RESULT2), .RESULT3(RESULT3),
    .ERROR_CODE0(ERROR_CODE0), .ERROR_CODE1(ERROR_CODE1),
    .ERROR_CODE2(ERROR_CODE2), .ERROR_CODE3(ERROR_CODE3),
    .IMAGE_READY(IMAGE_READY), .MODEL_READY(MODEL_READY)
  );

  integer cyc;
  initial begin
    H_A = 0; H_MEM_SEL = 5'b11111;
    H_LOAD_nOE = 1; H_LOAD_nWE = 1; LOAD_EN = 0;
    hd_val = 0; hd_en = 0;
    RESET_RAW = 0; START_RAW = 0; IMAGE_DONE_N = 1; MODEL_DONE_N = 1;
    repeat (40) @(posedge dut.CLK);
    RESET_RAW = 1;
    repeat (40) @(posedge dut.CLK);
    $display("after reset rstn=%b st=%b s1=%b s2=%b img=%b mdl=%b busy=%b done=%b bi=%b ri=%b",
             dut.RESET_N, dut.START, dut.B12A_1_HOSTIO__U10002.p5,
             dut.B12A_1_HOSTIO__U10002.p9, IMAGE_READY, MODEL_READY, BUSY, DONE,
             dut._B01_S01_Supervisor_BUSY_I, dut._B01_S01_Supervisor_READY_I);
    IMAGE_DONE_N = 0; MODEL_DONE_N = 0;
    repeat (8) @(posedge dut.CLK);
    IMAGE_DONE_N = 1; MODEL_DONE_N = 1;
    repeat (12) @(posedge dut.CLK);
    $display("after ready img=%b mdl=%b busy=%b bi=%b ri=%b",
             IMAGE_READY, MODEL_READY, BUSY,
             dut._B01_S01_Supervisor_BUSY_I, dut._B01_S01_Supervisor_READY_I);
    START_RAW = 1;
    repeat (12) @(posedge dut.CLK);
    START_RAW = 0;
    for (cyc = 0; cyc < 400; cyc = cyc + 1) begin
      repeat (100) @(posedge dut.CLK);
      $display("cyc=%0d busy=%b c1=%b req_start=%b qstb=%b req_done=%b req=%b we=%b mem=%b done=%b rv=%b err=%b st=%b%b%b%b%b idle=%b",
               cyc, BUSY, dut.C1_BUSY, dut.C1_REQ_START, dut.C1_REQ_QSTB,
               dut.C1_REQ_DONE, dut.REQ, dut.WE, dut.MEM_BUSY, DONE,
               RESULT_VALID, ERROR,
               dut._B01_S01_Supervisor_ST4, dut._B01_S01_Supervisor_ST3,
               dut._B01_S01_Supervisor_ST2, dut._B01_S01_Supervisor_ST1,
               dut._B01_S01_Supervisor_ST0,
               dut._B01_S01_Supervisor_IDLE_MATCH);
    end
    $finish;
  end
endmodule

