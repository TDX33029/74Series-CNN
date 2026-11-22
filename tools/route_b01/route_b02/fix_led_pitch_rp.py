#!/usr/bin/env python3
"""Make LED column pitch uniformly 122 mil and put RP1 at the power LED row.

Reads the current fresh dump, remaps the 22 non-power LEDs to a uniform 122 mil
ladder (LEDP1 stays at the bottom), and moves the Q + 2R sharing each old row
to the same new row so the per-LED back-side module pairing is preserved.
RP1 moves from its empty row to LEDP1's row (x stays in the 3246..3522 band).
"""
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DUMP = os.path.join(HERE, "B02_after_layout.json")
PLAN = os.path.join(HERE, "B02_led_pitch_fix_plan.json")
WIN = "5f9bd39e-f5b5-4f99-a343-c37a86c1dc0e"
DOC = "a8a7bb9eb952a5f7"
PITCH = 122.0

env = dict(os.environ)
env["MSYS_NO_PATHCONV"] = "1"


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=120, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def main():
    d = json.load(open(DUMP, encoding="utf-8"))
    cs = d["components"]
    leds = [c for c in cs if c["designator"].startswith("LED")
            and c["designator"] != "LEDP1"]
    ledp = [c for c in cs if c["designator"] == "LEDP1"][0]
    leds.sort(key=lambda c: c["y"])          # bottom (most negative) first
    bottom = ledp["y"] + PITCH               # first non-power row
    remap = {}
    for j, c in enumerate(leds):
        old = round(c["y"], 2)
        new = round(bottom + PITCH * j, 2)
        remap[old] = new
    print("LED rows remapped:", len(remap),
          "new bottom/top:", min(remap.values()), max(remap.values()), flush=True)

    moves = {}
    # every component whose y equals an old LED row follows that row
    for c in cs:
        old = round(c["y"], 2)
        if old in remap and c["designator"] != "J20101":
            moves[c["designator"]] = (c["primitiveId"], c["x"], remap[old],
                                      c["rotation"], c["layer"])
    # RP1 -> power LED row
    rp = [c for c in cs if c["designator"] == "RP1"][0]
    moves["RP1"] = (rp["primitiveId"], rp["x"], round(ledp["y"], 2),
                    rp["rotation"], rp["layer"])
    json.dump({k: {"primitiveId": v[0], "x": v[1], "y": v[2],
                   "rotation": v[3], "layer": v[4]} for k, v in moves.items()},
              open(PLAN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("components to move:", len(moves), flush=True)

    ok = 0
    fail = []
    for des, (pid, x, y, rot, layer) in sorted(moves.items()):
        patch = {"x": x, "y": y, "rotation": rot}
        cmd = ["easyeda", "pcb", "modify", "--id", pid,
               "--patch", json.dumps(patch), "--project", "74CNN-BRD",
               "--doc", DOC, "--window", WIN]
        for _ in range(3):
            rc, out = run(cmd)
            if '"verified": true' in out and '"ok": true' in out:
                break
            time.sleep(1)
        if '"verified": true' in out and '"ok": true' in out:
            ok += 1
        else:
            fail.append((des, rc, out[:200]))
    print("DONE ok=%d fail=%d" % (ok, len(fail)), flush=True)
    if fail:
        print("FAIL", json.dumps(fail[:10], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
