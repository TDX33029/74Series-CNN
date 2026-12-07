// Which 3-state output idiom does iverilog resolve correctly when several
// drivers sit on one net and all are enabled with the same value?
`timescale 1ns/1ps
module diag7;

  // (A) the idiom the models use today: conditional assign
  wire a1, a2;
  reg  qa = 1'b0, oe_a = 1'b0;
  assign a1 = oe_a ? 1'bz : qa;
  assign a2 = oe_a ? 1'bz : qa;
  wire [1:0] busA = {a1, a2};

  // (B) standard primitive bufif1
  wire b1, b2;
  reg  qb = 1'b0, oe_n_b = 1'b1;      // bufif1 enables on control=1
  bufif1 g1 (b1, qb, oe_n_b);
  bufif1 g2 (b2, qb, oe_n_b);
  wire [1:0] busB = {b1, b2};

  // (C) plain continuous assign from a reg (no tri-state at all)
  wire c1, c2;
  reg  qc = 1'b0;
  assign c1 = qc;
  assign c2 = qc;
  wire [1:0] busC = {c1, c2};

  initial begin
    #1;
    $display("A conditional-assign  x2 drivers, both 0 : busA=%b  (want 00)", busA);
    $display("B bufif1              x2 drivers, both 0 : busB=%b  (want 00)", busB);
    $display("C plain assign        x2 drivers, both 0 : busC=%b  (want 00)", busC);
    qa = 1'b1; qb = 1'b1; qc = 1'b1; #1;
    $display("--- after all drivers go to 1 ---");
    $display("A busA=%b   B busB=%b   C busC=%b", busA, busB, busC);
    $finish;
  end
endmodule
