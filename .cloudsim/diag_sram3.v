// Directly observe the SRAM model's internal din / din_lat across a write cycle.
`timescale 1ns/1ps
module diag13;
  reg [12:0] A = 13'd0;
  reg  nCS1 = 0, CS2 = 1, nOE = 0, nWE = 1;
  reg  [7:0] BUS = 8'hzz;

  wire [7:0] D;
  assign D = BUS;

  m_Memory_RAM_HY6264AxP u (
    .p2(A[12]), .p23(A[11]), .p21(A[10]), .p24(A[9]), .p25(A[8]),
    .p3(A[7]), .p4(A[6]), .p5(A[5]), .p6(A[4]), .p7(A[3]),
    .p8(A[2]), .p9(A[1]), .p10(A[0]),
    .p11(D[0]), .p12(D[1]), .p13(D[2]), .p15(D[3]),
    .p16(D[4]), .p17(D[5]), .p18(D[6]), .p19(D[7]),
    .p20(nCS1), .p26(CS2), .p22(nOE), .p27(nWE)
  );

  initial begin
    $display("-- start --");
    $display("p27(~WE)=%b  din=%b", nWE, u.din);
    BUS = 8'h5A;
    #1;
    $display("BUS=5A, before asserting ~WE :  din=%b", u.din);
    nWE = 0;
    #1;
    $display("~WE asserted                 :  din=%b  din_lat=%b", u.din, u.din_lat);
    #9;
    $display("~WE still low (9 ns later)   :  din=%b  din_lat=%b", u.din, u.din_lat);
    nWE = 1;
    #1;
    $display("~WE rising edge              :  din=%b  din_lat=%b  mem[0]=%b",
             u.din, u.din_lat, u.mem[0]);
    #9;
    $display("after release                :  mem[0]=%b", u.mem[0]);
    $finish;
  end
endmodule
