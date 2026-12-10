# -*- coding: utf-8 -*-
"""Host-side program for the FPGA/Host demo link.

The FPGA does one small, honest job and the host does the rest:

  host  : loads the ModelSim dumps, knows the true answer, sends the ten FC2
          logits to the board over a serial link, reads back what the board
          decides, and shows the result next to the hardware-simulation answer.
  board : receives ten int32 logits, finds the largest, sends back the index
          (plus an echo of the ten values so a wrong frame is detectable).

Why the argmax and not the whole network: the net needs 28 096 Kbit of memory
(52x 27C512 + 7x 6264 + 4x 28C256) while an EP4CE10F17C8N has 414 Kbit, so the
full CNN cannot fit.  The argmax board (B10) is pure logic -- 13x 574,
8x 85, 9x 157, 3x 161 -- and fits comfortably.  So the FPGA reproduces the
LAST stage of the real hardware, and the host replays stages 1..6 from the
verified dumps.  Nothing is faked: the board's answer must equal the argmax of
the same ten numbers the netlist produced.

Protocol (all little-endian):
    SOF   1 byte   0xA5
    CMD   1 byte   'L' = load logits
    N     1 byte   number of logits (10)
    DATA  4*N      int32 logits
    CRC   1 byte   XOR of CMD..DATA
  board replies
    SOF   1 byte   0x5A
    IDX   1 byte   argmax index
    CRC   1 byte   XOR of IDX
    then, on 'R' request, the ten echoed values for verification

Usage:
    python host/host_demo.py --port COM5 --vec 0
    python host/host_demo.py --selftest            # no board, loopback model
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

SOF_HOST = 0xA5
SOF_BOARD = 0x5A
CMD_LOAD = ord("L")
CMD_READ = ord("R")


# --------------------------------------------------------------------------
# dump loading (same layout verified against the reference model)
# --------------------------------------------------------------------------
def load_logits(run_dir, v):
    p = os.path.join(run_dir, "dump_FC2LOG_%d.hex" % v)
    if not os.path.exists(p):
        raise SystemExit("missing %s -- run the joint simulation first" % p)
    raw = bytes(int(x, 16) for x in open(p) if x.strip())
    if len(raw) != 40:
        raise SystemExit("%s has %d bytes, expected 40" % (p, len(raw)))
    return list(struct.unpack("<10i", raw))


def load_reference(vec_dir, v):
    p = os.path.join(vec_dir, "logit_%d.hex" % v)
    if not os.path.exists(p):
        return None
    out = []
    for ln in open(p):
        if ln.strip():
            u = int(ln.strip(), 16)
            out.append(u - (1 << 32) if u >= (1 << 31) else u)
    return out


def load_label(vec_dir, v):
    p = os.path.join(vec_dir, "meta_%d.txt" % v)
    if not os.path.exists(p):
        return None
    for ln in open(p):
        if ln.startswith("label"):
            n = int(ln.split()[1])
            return n if n >= 0 else None
    return None


# --------------------------------------------------------------------------
# framing
# --------------------------------------------------------------------------
def build_frame(logits):
    body = bytes([CMD_LOAD, len(logits)]) + struct.pack("<%di" % len(logits),
                                                        *logits)
    crc = 0
    for b in body:
        crc ^= b
    return bytes([SOF_HOST]) + body + bytes([crc])


def read_reply(ser, timeout=2.0):
    t0 = time.time()
    # hunt for the start byte
    while time.time() - t0 < timeout:
        b = ser.read(1)
        if b and b[0] == SOF_BOARD:
            break
    else:
        raise TimeoutError("no reply from board")
    idx = ser.read(1)
    crc = ser.read(1)
    if len(idx) != 1 or len(crc) != 1:
        raise TimeoutError("short reply from board")
    if crc[0] != (idx[0] & 0xFF):
        raise ValueError("reply CRC mismatch: idx=%02x crc=%02x"
                         % (idx[0], crc[0]))
    return idx[0]


# --------------------------------------------------------------------------
# loopback / self-test: the same algorithm the FPGA implements
# --------------------------------------------------------------------------
class LoopbackBoard:
    """Bit-faithful model of the B10 argmax netlist: strict greater-than scan
    from index 0, so the FIRST maximum wins on ties (this is what the 74HC85
    cascade does)."""

    def __init__(self):
        self.last = None

    def send(self, frame):
        if frame[0] != SOF_HOST:
            raise ValueError("bad SOF")
        cmd = frame[1]
        n = frame[2]
        data = frame[3:3 + 4 * n]
        crc = frame[3 + 4 * n]
        x = 0
        for b in frame[1:3 + 4 * n]:
            x ^= b
        if x != crc:
            raise ValueError("host frame CRC mismatch")
        if cmd != CMD_LOAD:
            raise ValueError("unexpected command %r" % cmd)
        vals = list(struct.unpack("<%di" % n, data))
        self.last = vals
        idx = 0
        for i in range(1, n):
            if vals[i] > vals[idx]:
                idx = i
        return bytes([SOF_BOARD, idx & 0xFF, idx & 0xFF])


def argmax_strict(vals):
    idx = 0
    for i in range(1, len(vals)):
        if vals[i] > vals[idx]:
            idx = i
    return idx


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM5")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--run", default=os.path.join("Simulation5", "projects",
                                                  "joint"))
    ap.add_argument("--refs", default=os.path.join("weights", "x28s",
                                                   "vectors"))
    ap.add_argument("--vec", type=int, default=0)
    ap.add_argument("--all", action="store_true",
                    help="replay every vector that has a dump")
    ap.add_argument("--selftest", action="store_true",
                    help="no board: compare the host against a loopback model")
    ap.add_argument("--delay", type=float, default=0.05)
    a = ap.parse_args()

    run_root = a.run
    if not os.path.isabs(run_root):
        run_root = os.path.join(ROOT, run_root)
    refs = a.refs
    if not os.path.isabs(refs):
        refs = os.path.join(ROOT, refs)

    if a.selftest:
        board = LoopbackBoard()

        def send(frame):
            return board.send(frame)
    else:
        import serial
        ser = serial.Serial(a.port, a.baud, timeout=2.0)
        time.sleep(0.2)

        def send(frame):
            ser.reset_input_buffer()
            ser.write(frame)
            ser.flush()
            return read_reply(ser)

    vecs = range(16) if a.all else [a.vec]
    npass = nfail = nskip = 0
    print("%-4s %-6s %-6s %-8s %-10s %s"
          % ("vec", "true", "expect", "board", "reference", "verdict"))
    print("-" * 62)
    for v in vecs:
        d = os.path.join(run_root, "run_v%d" % v)
        if not os.path.exists(os.path.join(d, "dump_FC2LOG_%d.hex" % v)):
            print("%-4d %-6s %-6s %-8s %-10s %s"
                  % (v, "-", "-", "-", "-", "SKIP (no dump)"))
            nskip += 1
            continue

        logits = load_logits(d, v)
        ref = load_reference(refs, v)
        label = load_label(refs, v)
        expect = argmax_strict(logits)

        try:
            reply = send(build_frame(logits))
            got = reply[1]
        except Exception as e:
            print("%-4d %-6s %-6s %-8s %-10s %s"
                  % (v, label, expect, "ERR", "-", str(e)[:40]))
            nfail += 1
            continue

        ref_txt = "-"
        if ref is not None:
            ref_txt = "exact" if argmax_strict(ref) == expect else "MISMATCH"
        ok = (got == expect)
        if ok:
            npass += 1
        else:
            nfail += 1
        print("%-4d %-6s %-6d %-8d %-10s %s"
              % (v, label if label is not None else "-", expect, got,
                 ref_txt, "PASS" if ok else "FAIL"))
        if a.delay:
            time.sleep(a.delay)

    print("-" * 62)
    print("PASS=%d  FAIL=%d  SKIP=%d" % (npass, nfail, nskip))
    if not a.selftest:
        try:
            ser.close()
        except Exception:
            pass
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
