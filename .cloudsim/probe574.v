// Minimal probe: does the 74HCT574 model drive its Q outputs in iverilog?
`timescale 1ns/1ps
module probe;
  reg clk = 0;
  reg oe  = 0;
  reg [7:0] d = 8'hA5;
  wire [7:0] q;

  m_74xx_74HCT574 dut (
    .p1(oe),
    .p2(d[0]), .p3(d[1]), .p4(d[2]), .p5(d[3]),
    .p6(d[4]), .p7(d[5]), .p8(d[6]), .p9(d[7]),
    .p11(clk),
    .p12(q[7]), .p13(q[6]), .p14(q[5]), .p15(q[4]),
    .p16(q[3]), .p17(q[2]), .p18(q[1]), .p19(q[0])
  );

  initial begin
    #1  oe = 1; #1 $display("OE=1  q=%b  (expect zz)", q);
    oe = 0;    #1 $display("OE=0  q=%b  (expect 00, reset state)", q);
    clk = 1;   #1 clk = 0; #1 $display("after posedge q=%b  (expect a5)", q);
    oe = 1;    #1 $display("OE=1 again q=%b  (expect zz)", q);
    $finish;
  end
endmodule
