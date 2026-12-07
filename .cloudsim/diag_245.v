// Does an enabled 74HC245 whose *source* side is z drag a net that another
// part is actively driving to 0?
//
// Real hardware: the 245's output stage simply drives whatever is on its A
// side.  If A is floating, the output is undefined but NOT high-impedance --
// so physically the bus would be in contention.  What does iverilog do?
`timescale 1ns/1ps
module diag8;

  // a 574 actively driving 0 (OE tied low)
  reg  q574 = 1'b0;
  wire d574;
  assign d574 = 1'b0 ? 1'bz : q574;

  // a 245 enabled in A->B direction, A side floating
  wire a_side;                  // undriven  -> z
  wire b_side;
  m_74xx_74HC245 xcvr (
    .p1(1'b1),                  // DIR: A -> B
    .p19(1'b0),                 // CE enabled (active low)
    .p2(a_side),                // A0
    .p18(b_side),               // B0
    .p3(), .p4(), .p5(), .p6(), .p7(), .p8(), .p9(),
    .p11(), .p12(), .p13(), .p14(), .p15(), .p16(), .p17()
  );

  // both on one bus
  wire bus;
  assign bus = d574;
  assign bus = b_side;

  // same 574 alone, for reference
  wire solo;
  assign solo = d574;

  initial begin
    #1;
    $display("a_side (245 input, floating) = %b", a_side);
    $display("b_side (245 output)          = %b", b_side);
    $display("d574   (574 output)          = %b", d574);
    $display("bus    (both on it)          = %b   <-- want 0", bus);
    $display("solo   (574 alone)           = %b   <-- want 0", solo);
    $finish;
  end
endmodule
