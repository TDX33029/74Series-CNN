"""Create parameterised testbench copies for the clock-frequency scan.

The DUT oscillator instance is X10001 (module m_Osc_ACH with parameter
HALF_NS = 62.5 ns => 8 MHz).  Each copy inserts a defparam that overrides
only that instance's HALF_NS; the original testbenches are never modified.

  f(Hz)     HALF_NS(ns)
  32000     15625
  100000    5000
  500000    1000
  1000000   500
  2000000   250
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "rtl_eda")
DST = os.path.join(HERE, "freq_scan")
FREQS = [(32000, 15625.0), (100000, 5000.0), (500000, 1000.0),
         (1000000, 500.0), (2000000, 250.0)]

for f, half in FREQS:
    d = os.path.join(DST, "f%d" % f)
    os.makedirs(d, exist_ok=True)
    for tb in ("tb_cnn74.v", "tb_numeric.v"):
        text = open(os.path.join(SRC, tb), encoding="utf-8").read()
        marker = "module %s;" % tb[:-2]
        assert marker in text, (tb, marker)
        inject = "\n  // FREQ SCAN: override the on-board oscillator half-period\n" \
                 "  defparam dut.X10001.HALF_NS = %s;\n" % half
        text = text.replace(marker, marker + inject, 1)
        open(os.path.join(d, tb), "w", encoding="utf-8", newline="\n").write(text)
    # a small README card for the frequency
    with open(os.path.join(d, "freq.txt"), "w") as fh:
        fh.write("frequency_hz %d\nhalf_period_ns %s\nclock_period_ns %s\n"
                 % (f, half, 2 * half))
    print("f=%d Hz  HALF_NS=%s ns -> %s" % (f, half, d))
