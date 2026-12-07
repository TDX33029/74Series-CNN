// Watch the model's internal din / a / sel / oe cycle by cycle to find out
// which one is x when the write commits.
`timescale 1ns/1ps
module diag15;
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

  task show;
    input [63:0] tag;
    begin
      $display("%0d %0s: p27=%b nOE=%b sel=%b oe=%b a=%b din=%b mem0=%b",
               $time, tag, nWE, nOE, u.sel, u.oe, u.a, u.din, u.mem[0]);
    end
  endtask

  initial begin
    #5  show("t=5  init");
    #5  ; // no-op
    show("t=5  again");
    BUS = 8'h5A; nOE = 1; nWE = 0;      // same instant, t=5
    show("t=5  drive");
    #5  show("t=10 before WE rise");
    nWE = 1;
    show("t=10 WE rose (same delta)");
    #1  show("t=11 after");
    #9  BUS = 8'hzz; nOE = 0;
    #1  show("t=21 read");
    $display("D=%b  mem0=%b", D, u.mem[0]);
    $finish;
  end
endmodule
