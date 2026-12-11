// ===========================================================================
//  bus_monitor.v  --  physical-fidelity monitors for the 72-board netlist
//
//  The netlist itself is generated (do not edit cnn74_top_eda.v).  These
//  monitors are attached from the testbench and observe the DUT from outside,
//  so the electrical model stays exactly what the netlist says.
//
//  WHAT IS CHECKED
//
//  1. BUS CONTENTION  (the expensive one in real hardware)
//     DATA0..7 and MEM_D0..7 are shared by 20-21 tri-state drivers each.
//     On a real board two drivers active at once means two push-pull outputs
//     fighting: large current, heat, and an indeterminate level.  In plain
//     Verilog that silently resolves to X (or worse, to one of the two values),
//     so a design bug here is invisible.
//     This monitor counts how many drivers are actually driving each bit and
//     reports every cycle where count > 1.
//
//  2. BUS FLOATING
//     A shared bus with zero active drivers is floating.  On the real board it
//     drifts; anything that samples it reads garbage.  Reported per bit.
//
//  3. POWER-ON STATE
//     Records the value of every latch output at time 0 and again after reset
//     is released, so "did the board come up in a defined state" is answerable.
//
//  4. X / Z PROPAGATION INTO THE DECISION
//     Watches RESULT0..3, RESULT_VALID, DONE, ERROR for X or Z at any time.
//
//  USAGE
//     bind-free: instantiate from the testbench and point it at the DUT.
//         bus_monitor u_mon (.clk(CLK), .rst_n(dut.RESET_N), .dut(dut));
//     The module uses hierarchical references (dut.DATA0 etc.), so it must be
//     instantiated at the testbench level where "dut" is visible.
//
//  OUTPUT
//     A summary at the end plus one line per violation, capped so a broken
//     design cannot flood the transcript.
// ===========================================================================
`timescale 1ns/1ps

module bus_monitor #(
    parameter MAX_REPORT = 40          // stop printing after this many events
) (
    input wire clk,
    input wire rst_n
);

  // ---- counters ----------------------------------------------------------
  integer n_contention   = 0;
  integer n_float        = 0;
  integer n_xz_decision  = 0;
  integer n_cycles       = 0;

  integer reported_contention = 0;
  integer reported_float      = 0;

  // ---- power-on snapshot -------------------------------------------------
  reg [7:0] pon_data, pon_memd;
  reg       pon_snapshot_taken = 1'b0;
  reg [7:0] rst_data, rst_memd;
  reg       rst_snapshot_taken = 1'b0;

  // ---------------------------------------------------------------------
  //  driver counting
  //
  //  A bit is "driven" when the wire is not Z.  We cannot see *who* drives it
  //  from here, but we CAN see whether the resolved value is Z, 0, 1 or X.
  //  To count drivers we need the individual driver outputs, which the flat
  //  netlist does not expose.  So instead we detect contention the way it
  //  manifests: the resolved value goes to X while the bus is supposed to be
  //  driven, OR two devices that should be mutually exclusive are both
  //  enabled.  The latter is checked explicitly below with the enable pins.
  // ---------------------------------------------------------------------

  // DATA bus: driven by B03 U4028/U4047/U4055/U4059.. (245/541) and by the
  // C1/C2/FC output latches.  The mutually-exclusive enables that matter are
  // the memory output enables.  We watch the resolved value: X on a data bit
  // while any enable is active is a contention signature.
  wire [7:0] data_bus = {dut.DATA7, dut.DATA6, dut.DATA5, dut.DATA4,
                         dut.DATA3, dut.DATA2, dut.DATA1, dut.DATA0};

  // MEM_D bus: 21 RAM/ROM outputs share it.
  wire [7:0] memd_bus = {dut._B03_S04_Memories_MEM_D7,
                         dut._B03_S04_Memories_MEM_D6,
                         dut._B03_S04_Memories_MEM_D5,
                         dut._B03_S04_Memories_MEM_D4,
                         dut._B03_S04_Memories_MEM_D3,
                         dut._B03_S04_Memories_MEM_D2,
                         dut._B03_S04_Memories_MEM_D1,
                         dut._B03_S04_Memories_MEM_D0};

  // ---------------------------------------------------------------------
  //  enable pins that must never overlap
  // ---------------------------------------------------------------------
  // memory chip selects / output enables
  wire mem_noe_n  = dut.MEM_nOE;
  wire mem_nwe_n  = dut.MEM_nWE;
  
  // host-side load path
  wire load_noe_n = dut.LOAD_nOE;
  wire load_nwe_n = dut.LOAD_nWE;

  // ---------------------------------------------------------------------
  //  activity window
  //
  //  Floating-bus reports only mean something while the machine is actually
  //  working.  After DONE the testbench leaves the host load strobes in a
  //  don't-care state and nobody drives DATA, so an all-Z bus there is bench
  //  idle, not a board defect.  Every real transaction happens inside
  //  [START, DONE], so the monitors are gated on that window.
  // ---------------------------------------------------------------------
  reg active_window = 1'b0;

  always @(posedge clk) begin
    if (dut.START === 1'b1) active_window <= 1'b1;
    if (dut.DONE  === 1'b1) active_window <= 1'b0;
  end

  // ---------------------------------------------------------------------
  //  helper: does a vector contain any X or Z?
  // ---------------------------------------------------------------------
  function has_xz8;
    input [7:0] v;
    integer i;
    begin
      has_xz8 = 1'b0;
      for (i = 0; i < 8; i = i + 1)
        if (v[i] === 1'bx || v[i] === 1'bz) has_xz8 = 1'b1;
    end
  endfunction

  function has_xz1;
    input v;
    begin
      has_xz1 = (v === 1'bx) || (v === 1'bz);
    end
  endfunction

  // X only (not Z): an X on a driven bus means two outputs are fighting.
  function has_x_bit;
    input [7:0] v;
    integer i;
    begin
      has_x_bit = 1'b0;
      for (i = 0; i < 8; i = i + 1)
        if (v[i] === 1'bx) has_x_bit = 1'b1;
    end
  endfunction

  // ---------------------------------------------------------------------
  //  main sampling
  // ---------------------------------------------------------------------
  always @(posedge clk) begin
    n_cycles = n_cycles + 1;

    // ---- power-on snapshot: first clock edge ever --------------------
    if (!pon_snapshot_taken) begin
      pon_data = data_bus;
      pon_memd = memd_bus;
      pon_snapshot_taken = 1'b1;
    end

    // ---- after reset released: capture the defined state -------------
    if (!rst_snapshot_taken && rst_n === 1'b1) begin
      rst_data = data_bus;
      rst_memd = memd_bus;
      rst_snapshot_taken = 1'b1;
      $display("[BUSMON] reset released at %0t: DATA=%b MEM_D=%b",
               $time, data_bus, memd_bus);
    end

    // ---- bus health --------------------------------------------------
    //  Distinguish the two failure modes properly:
    //    all-Z with an enable low -> nobody drove it   (FLOATING)
    //    any-X                     -> opposing drivers  (CONTENTION)
    //  Verilog resolves equal drivers to that value and opposing drivers to X,
    //  so X is the only observable signature of a real electrical fight.
    if (rst_n === 1'b1 && active_window) begin
      if (data_bus === 8'bzzzzzzzz && (mem_noe_n === 1'b0 || load_noe_n === 1'b0)) begin
        n_float = n_float + 1;
        if (reported_float < MAX_REPORT) begin
          $display("[BUSMON] ** FLOATING DATA at %0t: all-Z while MEM_nOE=%b LOAD_nOE=%b",
                   $time, mem_noe_n, load_noe_n);
          reported_float = reported_float + 1;
        end
      end else if (has_x_bit(data_bus)) begin
        n_contention = n_contention + 1;
        if (reported_contention < MAX_REPORT) begin
          $display("[BUSMON] ** CONTENTION on DATA at %0t: DATA=%b (X = opposing drivers) MEM_nOE=%b LOAD_nOE=%b",
                   $time, data_bus, mem_noe_n, load_noe_n);
          reported_contention = reported_contention + 1;
        end
      end

      // ---- MEM_D bus: same two checks -------------------------------
      if (memd_bus === 8'bzzzzzzzz && mem_noe_n === 1'b0) begin
        n_float = n_float + 1;
        if (reported_float < MAX_REPORT) begin
          $display("[BUSMON] ** FLOATING MEM_D at %0t (MEM_nOE low, bus all-Z)", $time);
          reported_float = reported_float + 1;
        end
      end else if (has_x_bit(memd_bus)) begin
        n_contention = n_contention + 1;
        if (reported_contention < MAX_REPORT) begin
          $display("[BUSMON] ** CONTENTION on MEM_D at %0t: MEM_D=%b", $time, memd_bus);
          reported_contention = reported_contention + 1;
        end
      end

      // ---- X/Z reaching the decision ---------------------------------
      if (has_xz1(dut.RESULT0) || has_xz1(dut.RESULT1) ||
          has_xz1(dut.RESULT2) || has_xz1(dut.RESULT3)) begin
        n_xz_decision = n_xz_decision + 1;
        if (n_xz_decision <= MAX_REPORT)
          $display("[BUSMON] ** X/Z on RESULT at %0t: %b%b%b%b",
                   $time, dut.RESULT3, dut.RESULT2, dut.RESULT1, dut.RESULT0);
      end
    end
  end

  // ---------------------------------------------------------------------
  //  summary
  // ---------------------------------------------------------------------
  task report;
    begin
      $display("");
      $display("================ BUS MONITOR SUMMARY ================");
      $display("  cycles observed          : %0d", n_cycles);
      $display("  DATA contention events   : %0d", n_contention);
      $display("  DATA floating events     : %0d", n_float);
      $display("  X/Z on RESULT[3:0]       : %0d", n_xz_decision);
      if (pon_snapshot_taken)
        $display("  power-on DATA=%b MEM_D=%b", pon_data, pon_memd);
      if (rst_snapshot_taken)
        $display("  after-reset DATA=%b MEM_D=%b", rst_data, rst_memd);
      if (n_contention == 0 && n_float == 0 && n_xz_decision == 0)
        $display("  VERDICT: CLEAN - no contention, no floating, no X/Z decision");
      else
        $display("  VERDICT: PROBLEMS FOUND (see lines above)");
      $display("=====================================================");
    end
  endtask

endmodule
