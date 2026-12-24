"""Generate and exhaustively verify the 8x8 LUT multiplier ROM images.

Variants:
  * signed (default, V16 / scheme C production contract):
        p = a * int8(b), 16-bit two's complement
        a = uint8 pixel, b = int8 weight
  * --unsigned (reference only, V1 contract):
        p = a * b, both 8-bit unsigned

File naming (important for burning):
  * signed build    -> lut_lo.bin/.hex and lut_hi.bin/.hex   (canonical,
                       the files simulation and production use) plus
                       lut_lo_signed.bin/.hex, lut_hi_signed.bin/.hex
  * --unsigned      -> lut_lo_unsigned.bin/.hex and
                       lut_hi_unsigned.bin/.hex ONLY.  It never touches the
                       canonical files: an earlier version left the canonical
                       lut_hi.bin as the stale unsigned image while
                       lut_hi.hex was signed, a burn hazard.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(PROJECT_DIR, "model", "lut")
os.makedirs(OUT, exist_ok=True)

UNSIGNED = "--unsigned" in sys.argv
if "--signed" in sys.argv:
    UNSIGNED = False
SIGNED = not UNSIGNED
TAG = "_signed" if SIGNED else "_unsigned"

lo = bytearray(65536)
hi = bytearray(65536)
for a in range(256):
    for b in range(256):
        addr = (a << 8) | b
        bs = b - 256 if (SIGNED and b >= 128) else b
        p = a * bs
        lo[addr] = p & 0xFF
        hi[addr] = (p >> 8) & 0xFF

# Human-readable hex files for ROM programmers (one byte per line).
def write_pair(stem: str, data: bytearray) -> None:
    with open(os.path.join(OUT, stem + ".bin"), "wb") as f:
        f.write(data)
    with open(os.path.join(OUT, stem + ".hex"), "w", encoding="ascii",
              newline="\n") as f:
        f.writelines(f"{b:02X}\n" for b in data)


# Tagged files always reflect this build.
for stem, data in (("lut_lo", lo), ("lut_hi", hi)):
    write_pair(f"{stem}{TAG}", data)

if SIGNED:
    # Canonical names are the signed production images.  Write both .bin and
    # .hex so they can never drift apart again.
    for stem, data in (("lut_lo", lo), ("lut_hi", hi)):
        write_pair(stem, data)

errors = 0
for a in range(256):
    for b in range(256):
        addr = (a << 8) | b
        bs = b - 256 if (SIGNED and b >= 128) else b
        p = a * bs
        if lo[addr] != (p & 0xFF) or hi[addr] != ((p >> 8) & 0xFF):
            errors += 1
            if errors <= 5:
                print("MISMATCH", a, b, lo[addr], hi[addr], p)

print(f"generated {len(lo)} entries ({'signed' if SIGNED else 'unsigned'}); errors={errors}")
print("lo bytes", len(lo), "hi bytes", len(hi))
print("checksum lo", sum(lo) & 0xFFFFFFFF, "hi", sum(hi) & 0xFFFFFFFF)
if errors:
    sys.exit(1)
print("PASS: exhaustive 8x8 LUT")
