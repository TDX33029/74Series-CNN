// Reproduce the divergence: a 3-state buffer with OE tied low, whose D input
// becomes z on a clock edge.  Verilog says q <= z, so the register latches z.
// Does iverilog then keep driving z onto a shared bus forever?
`timescale 1ns/1ps
module diag5;
  reg clk = 0;
  reg [7:0] d;
  wire [7:0] q;

  m_74xx_74HCT574 dut (.p1(1'b0),
    .p2(d[0]), .p3(d[1]), .p4(d[2]), .p5(d[3]),
    .p6(d[4]), .p7(d[5]), .p8(d[6]), .p9(d[7]),
    .p11(clk),
    .p12(q[7]), .p13(q[6]), .p14(q[5]), .p15(q[4]),
    .p16(q[3]), .p17(q[2]), .p18(q[1]), .p19(q[0]));

  initial begin
    d = 8'hA5;
    #1 clk = 1; #1 clk = 0; #1
    $display("1) D=a5 -> q=%b (expect a5)", q);

    d = 8'hzz;
    #1 clk = 1; #1 clk = 0; #1
    $display("2) D=zz -> q=%b (expect zz; ModelSim may give 00)", q);

    d = 8'h5A;
    #1 clk = 1; #1 clk = 0; #1
    $display("3) D=5a -> q=%b (recovery? zz stays zz if latched)", q);
    $finish;
  end
endmodule
