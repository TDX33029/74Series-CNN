// 最小复现: 只读 fc1_weight.hex 并经主机路径写入 MEM_SEL=10, 看是否必现内核故障
`timescale 1ns/1ps
module tb_fc1load_probe;
  reg [15:0] H_A;
  wire H_D0,H_D1,H_D2,H_D3,H_D4,H_D5,H_D6,H_D7;
  reg [7:0] hd_val = 8'h00; reg hd_en = 1'b0;
  assign H_D0 = hd_en ? hd_val[0] : 1'bz;
  assign H_D1 = hd_en ? hd_val[1] : 1'bz;
  assign H_D2 = hd_en ? hd_val[2] : 1'bz;
  assign H_D3 = hd_en ? hd_val[3] : 1'bz;
  assign H_D4 = hd_en ? hd_val[4] : 1'bz;
  assign H_D5 = hd_en ? hd_val[5] : 1'bz;
  assign H_D6 = hd_en ? hd_val[6] : 1'bz;
  assign H_D7 = hd_en ? hd_val[7] : 1'bz;
  reg [4:0] H_MEM_SEL; reg H_LOAD_nOE, H_LOAD_nWE, LOAD_EN;
  reg START_RAW, RESET_RAW, IMAGE_DONE_N, MODEL_DONE_N;
  wire BUSY, DONE, RESULT_VALID, ERROR, IMAGE_READY, MODEL_READY;
  wire R0,R1,R2,R3,E0,E1,E2,E3;
  cnn74_top dut (
    .H_A0(H_A[0]),.H_A1(H_A[1]),.H_A2(H_A[2]),.H_A3(H_A[3]),.H_A4(H_A[4]),.H_A5(H_A[5]),.H_A6(H_A[6]),.H_A7(H_A[7]),
    .H_A8(H_A[8]),.H_A9(H_A[9]),.H_A10(H_A[10]),.H_A11(H_A[11]),.H_A12(H_A[12]),.H_A13(H_A[13]),.H_A14(H_A[14]),.H_A15(H_A[15]),
    .H_D0(H_D0),.H_D1(H_D1),.H_D2(H_D2),.H_D3(H_D3),.H_D4(H_D4),.H_D5(H_D5),.H_D6(H_D6),.H_D7(H_D7),
    .H_MEM_SEL0(H_MEM_SEL[0]),.H_MEM_SEL1(H_MEM_SEL[1]),.H_MEM_SEL2(H_MEM_SEL[2]),.H_MEM_SEL3(H_MEM_SEL[3]),.H_MEM_SEL4(H_MEM_SEL[4]),
    .H_LOAD_nOE(H_LOAD_nOE),.H_LOAD_nWE(H_LOAD_nWE),.LOAD_EN(LOAD_EN),
    .START_RAW(START_RAW),.RESET_RAW(RESET_RAW),.IMAGE_DONE_N(IMAGE_DONE_N),.MODEL_DONE_N(MODEL_DONE_N),
    .BUSY(BUSY),.DONE(DONE),.RESULT_VALID(RESULT_VALID),.ERROR(ERROR),
    .RESULT0(R0),.RESULT1(R1),.RESULT2(R2),.RESULT3(R3),
    .ERROR_CODE0(E0),.ERROR_CODE1(E1),.ERROR_CODE2(E2),.ERROR_CODE3(E3),
    .IMAGE_READY(IMAGE_READY),.MODEL_READY(MODEL_READY));
  wire CLK = dut.CLK;
  reg [7:0] payload [0:16383];
  reg [1023:0] fname, wbase;
  integer i, n;
  task host_write;
    input [15:0] addr; input [7:0] data; input [4:0] sel;
    begin
      H_A=addr; H_MEM_SEL=sel; LOAD_EN=1'b1; H_LOAD_nOE=1'b1; H_LOAD_nWE=1'b1;
      hd_val=data; hd_en=1'b1;
      repeat (4) @(posedge CLK);
      H_LOAD_nWE=1'b0;
      repeat (4) @(posedge CLK);
      H_LOAD_nWE=1'b1;
      repeat (4) @(posedge CLK);
    end
  endtask
  task host_idle;
    begin LOAD_EN=0; H_LOAD_nOE=1; H_LOAD_nWE=1; H_MEM_SEL=5'b11111; hd_en=0;
      repeat (4) @(posedge CLK); end
  endtask
  initial begin
    H_A=0; H_MEM_SEL=5'b11111; H_LOAD_nOE=1; H_LOAD_nWE=1; LOAD_EN=0;
    START_RAW=0; RESET_RAW=1; IMAGE_DONE_N=1; MODEL_DONE_N=1;
    repeat (10) @(posedge CLK);
    RESET_RAW=0; repeat (20) @(posedge CLK); RESET_RAW=1; repeat (20) @(posedge CLK);
    host_idle();
    wbase = "D:/Document/tempPrj/74Series-CNN/weights/x28s/";
    $sformat(fname, "%0sfc1_weight.hex", wbase);
    $display("PROBE read %0s", fname);
    $readmemh(fname, payload);
    $display("PROBE readmem done payload0=%02h payload12799=%02h", payload[0], payload[12799]);
    n = 12800;
    for (i=0;i<n;i=i+1) begin
      host_write(i[15:0], payload[i], 5'd10);
      if (i<3 || i==12799) $display("PROBE wrote i=%0d D=%02h", i, payload[i]);
    end
    host_idle();
    $display("PROBE DONE all %0d bytes", n);
    $finish;
  end
endmodule
