// Same as diag_sram2 but the writes start at t=100ns instead of t=0,
// to separate "model write path is broken" from "t=0 initialisation artefact".
`timescale 1ns/1ps
module diag14;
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
    #100;                                        // <-- not at t=0

    // ---- write 0x5A to addr 0 ----
    A = 13'd0; BUS = 8'h5A; nOE = 1; nWE = 0;
    #10;
    nWE = 1;
    #10;
    BUS = 8'hzz;
    nOE = 0; #10;
    $display("read addr0 = %b  (expect 01011010)", D);

    // ---- write 0xC3 to addr 5 ----
    A = 13'd5; BUS = 8'hC3; nOE = 1; nWE = 0;
    #10 nWE = 1; #10 BUS = 8'hzz;
    nOE = 0; #10;
    $display("read addr5 = %b  (expect 11000011)", D);

    nOE = 1; #10;
    $display("nOE=1      = %b  (expect zzzzzzzz)", D);
    $finish;
  end
endmodule
