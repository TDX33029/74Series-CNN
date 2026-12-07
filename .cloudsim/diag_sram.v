// Does the 8Kx8 SRAM model drive its data pins in iverilog when selected?
// Pin map (from models_eda.v):
//   A0..A12 = 10,9,8,7,6,5,4,3,25,24,21,23,2
//   I/O0..7 = 11,12,13,15,16,17,18,19
//   ~CS1=20  CS2=26  ~OE=22  ~WE=27
`timescale 1ns/1ps
module diag11;
  reg [12:0] A = 13'd0;
  reg  nCS1 = 0, CS2 = 1, nOE = 0, nWE = 1;
  reg  [7:0] DIN = 8'h5A;
  wire [7:0] D;

  assign D = (nWE == 1'b0) ? DIN : 8'hzz;

  m_Memory_RAM_HY6264AxP u (
    .p2(A[12]), .p23(A[11]), .p21(A[10]), .p24(A[9]), .p25(A[8]),
    .p3(A[7]), .p4(A[6]), .p5(A[5]), .p6(A[4]), .p7(A[3]),
    .p8(A[2]), .p9(A[1]), .p10(A[0]),
    .p11(D[0]), .p12(D[1]), .p13(D[2]), .p15(D[3]),
    .p16(D[4]), .p17(D[5]), .p18(D[6]), .p19(D[7]),
    .p20(nCS1), .p26(CS2), .p22(nOE), .p27(nWE)
  );

  initial begin
    nCS1 = 0; CS2 = 1; nWE = 0; nOE = 1; A = 13'd0; DIN = 8'h5A;
    #10 nWE = 1;
    nOE = 0; #10;
    $display("read  addr0 = %b  (expect 01011010)", D);
    A = 13'd1; #10;
    $display("read  addr1 = %b  (expect 00000000)", D);
    nCS1 = 1; #10;
    $display("nCS1=1      = %b  (expect zzzzzzzz)", D);
    $finish;
  end
endmodule
