# ===========================================================================
#  wave_demo.do  --  ModelSim GUI waveform demo of the 72-board netlist
#
#  WHAT THIS SHOWS
#    RESULT3..0  the four output wires of the B10 ARGMAX board (74HCT574
#                latch outputs).  Their binary value IS the recognised digit:
#                    0000 = 0     0011 = 3     0111 = 7
#    RESULT_VALID / DONE / BUSY    the completion handshake
#    C1_DONE .. ARGMAX_DONE        the seven pipeline stages, each a real
#                                  signal produced by the board's own state
#                                  machine
#    DATA / MEM_D                  the shared tri-state buses, with the
#                                  bus_monitor verdict in the transcript
#
#  HOW TO RUN
#    Double-click  ..\wave_demo.bat   (stages weights, then opens the GUI)
#    or, by hand from projects\joint\run_v0:
#        vsim -gui -do ../wave_demo.do
#
#  PREREQUISITES
#    * the image must be staged in  <repo>\.work_image\vectors\img_0.hex
#      (run_image.py does this; wave_demo.bat does it too)
#    * the design must be compiled into  projects\joint\work2020
#      (see the build recipe at the bottom of this file)
#    * the working directory MUST be projects\joint\run_v0 -- the ROM images
#      (init\*.hex) and the weights are opened relative to the CWD
# ===========================================================================

# ---- load the pre-compiled library ---------------------------------------
# run_v0\modelsim.ini maps "work" to ..\work2020, so this resolves correctly.
# +acc keeps RESULT0..3 visible (vopt would otherwise prune them as dead code).
#
# WBASE can be overridden from the caller (run_image.py --gui sets it to the
# scratch directory holding the image under test).  The default points at the
# shared .work_image scratch area, which is where wave_demo.bat stages things.
if {[info exists ::env(WBASE)]} {
    set wb $::env(WBASE)
} else {
    set wb "D:/Document/tempPrj/74Series-CNN/.work_image"
}
vsim -voptargs="+acc" -work work tb_numeric +nvec=1 +vfirst=0 "+wbase=$wb/"

# ---- the four output lines -----------------------------------------------
add wave -noupdate -divider "=== B10 OUTPUT LINES (binary value = recognised digit) ==="
add wave -noupdate -color {Spring Green} -height 38 -radix binary /tb_numeric/RESULT3
add wave -noupdate -color {Spring Green} -height 38 -radix binary /tb_numeric/RESULT2
add wave -noupdate -color {Spring Green} -height 38 -radix binary /tb_numeric/RESULT1
add wave -noupdate -color {Spring Green} -height 38 -radix binary /tb_numeric/RESULT0
add wave -noupdate -divider "=== same four bits as one number ==="
add wave -noupdate -color {Spring Green} -height 48 -radix unsigned /tb_numeric/RESULT3 /tb_numeric/RESULT2 /tb_numeric/RESULT1 /tb_numeric/RESULT0

# ---- handshake ------------------------------------------------------------
add wave -noupdate -divider "=== handshake ==="
add wave -noupdate -color Cyan   /tb_numeric/RESULT_VALID
add wave -noupdate -color Cyan   /tb_numeric/DONE
add wave -noupdate -color Cyan   /tb_numeric/BUSY
add wave -noupdate -color Red    /tb_numeric/ERROR
add wave -noupdate -color Yellow /tb_numeric/IMAGE_READY
add wave -noupdate -color Yellow /tb_numeric/MODEL_READY

# ---- seven pipeline stages ------------------------------------------------
add wave -noupdate -divider "=== seven pipeline stages ==="
add wave -noupdate -color {Medium Orchid} /tb_numeric/dut/C1_DONE
add wave -noupdate -color {Medium Orchid} /tb_numeric/dut/P1_DONE
add wave -noupdate -color {Medium Orchid} /tb_numeric/dut/C2_DONE
add wave -noupdate -color {Medium Orchid} /tb_numeric/dut/P2_DONE
add wave -noupdate -color {Medium Orchid} /tb_numeric/dut/FC1_DONE
add wave -noupdate -color {Medium Orchid} /tb_numeric/dut/FC2_DONE
add wave -noupdate -color {Medium Orchid} /tb_numeric/dut/ARGMAX_DONE

# ---- shared tri-state buses (this is where a real board would short) ------
add wave -noupdate -divider "=== shared DATA bus (20 tri-state drivers) ==="
add wave -noupdate -color {Orange Red} -radix binary -height 30 /tb_numeric/dut/DATA7 /tb_numeric/dut/DATA6 /tb_numeric/dut/DATA5 /tb_numeric/dut/DATA4 /tb_numeric/dut/DATA3 /tb_numeric/dut/DATA2 /tb_numeric/dut/DATA1 /tb_numeric/dut/DATA0
add wave -noupdate -divider "=== shared MEM_D bus (21 RAM/ROM drivers) ==="
add wave -noupdate -color {Orange Red} -radix binary -height 30 /tb_numeric/dut/_B03_S04_Memories_MEM_D7 /tb_numeric/dut/_B03_S04_Memories_MEM_D6 /tb_numeric/dut/_B03_S04_Memories_MEM_D5 /tb_numeric/dut/_B03_S04_Memories_MEM_D4 /tb_numeric/dut/_B03_S04_Memories_MEM_D3 /tb_numeric/dut/_B03_S04_Memories_MEM_D2 /tb_numeric/dut/_B03_S04_Memories_MEM_D1 /tb_numeric/dut/_B03_S04_Memories_MEM_D0
add wave -noupdate -divider "=== bus enables ==="
add wave -noupdate -color Gold /tb_numeric/dut/MEM_nOE
add wave -noupdate -color Gold /tb_numeric/dut/MEM_nWE
add wave -noupdate -color Gold /tb_numeric/dut/LOAD_nOE
add wave -noupdate -color Gold /tb_numeric/dut/LOAD_nWE

# ---- clock and control ----------------------------------------------------
add wave -noupdate -divider "=== clock / control ==="
add wave -noupdate -color Gray80 /tb_numeric/CLK
add wave -noupdate -color Gray80 /tb_numeric/START_RAW
add wave -noupdate -color Gray80 /tb_numeric/RESET_RAW

# ---- run ------------------------------------------------------------------
echo ""
echo "=== running the 72-board netlist (about 30 s) ==="
run -all

# ---- zoom to the interesting part ----------------------------------------
# The whole run is ~0.752 s of simulated time.  The decision lands in the last
# few microseconds, so zoom there or you will only see a wall of clock edges.
echo "=== zooming to the decision window ==="
catch { wave zoom range 751.980us 751.998us }
catch { wave cursor set 751.991us }

echo ""
echo "================================================================"
echo "  RESULT3..0 binary value is the recognised digit."
echo "  Look in the transcript for:"
echo "     vector 0: argmax_sw=<n> argmax_hw=<n> (RESULT=<bits>)"
echo "     BUS MONITOR SUMMARY ... VERDICT: CLEAN"
echo ""
echo "  wave zoom full    -- see all seven stage pulses"
echo "================================================================"

# ===========================================================================
#  Rebuilding the library (only needed after editing the RTL or the testbench)
#
#    cd projects\joint
#    vlib work2020
#    vlog -work work2020 -sv <repo>\Simulation4\rtl_eda\models_eda.v
#    vlog -work work2020 -sv <repo>\Simulation4\rtl_eda\cnn74_top_eda.v
#    vlog -work work2020 -sv +define+BUS_MONITOR <repo>\Simulation5\projects\joint\bus_monitor.v <repo>\Simulation4\rtl_eda\tb_numeric_current.v
# ===========================================================================
