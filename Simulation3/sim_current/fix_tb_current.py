# -*- coding: utf-8 -*-
"""Map the legacy tb_numeric probes to the current 73-board DUT instance names."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "rtl_eda", "tb_numeric.v")
DST = os.path.join(HERE, "rtl_eda", "tb_numeric_current.v")

MAP = {
    "U4001": "B03_1_MEMORY__U4001",
    "U4002": "B03_1_MEMORY__U4002",
    "U4003": "B03_1_MEMORY__U4003",
    "U4004": "B03_1_MEMORY__U4004",
    "U4005": "B03_3_MEMORY__U4005",
    "U4006": "B03_1_MEMORY__U4006",
    "U4007": "B03_1_MEMORY__U4007",
    "U4008": "B03_3_MEMORY__U4008",
    "U4009": "B03_2_MEMORY__U4009",
    "U4010": "B03_2_MEMORY__U4010",
    "U4011": "B03_2_MEMORY__U4011",
    "U5010": "B05A_4_POOL1__U5010",
    "U7140": "B04R_CONV1_9__U89",
}

text = open(SRC, encoding="utf-8").read()
for old, new in sorted(MAP.items(), key=lambda kv: -len(kv[0])):
    text = re.sub(r"dut\." + re.escape(old) + r"\b", "dut." + new, text)

# The Pool1 MAX register outputs are not exported as named nets in the split
# B05A-4 netlist; they are debug-only in this TB.  Keep the display field at 0
# instead of referencing nets that do not exist.
text = re.sub(
    r"wire \[7:0\] PMAXW = \{.*?\};",
    "wire [7:0] PMAXW = 8'h00;",
    text,
    flags=re.S,
)

open(DST, "w", encoding="utf-8", newline="\n").write(text)
print("wrote", DST)
print("legacy refs left", len(re.findall(r"dut\.(?:U4001|U4002|U4003|U4004|U4005|U4006|U4007|U4008|U4009|U4010|U4011|U5010|U7140)\b", text)))
print("MAX refs left", len(re.findall(r"dut\._B05_S05_Pool1_MAX", text)))
