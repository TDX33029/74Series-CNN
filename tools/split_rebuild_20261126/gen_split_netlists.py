"""Generate split Protel2 .txt netlists from the final partition JSON files.

Each new board gets:
  - the full component block of every assigned ref (verbatim from source),
  - every net the source had, restricted to pins of assigned refs,
  - a new 64-pin connector component J<new> with power pins on the mandated
    nets and signal pins on the board's assigned signal nets (connector pins
    are skipped by gen_eda_dut, so DUT logic is unchanged).

Output: split_netlists/<new_board>.txt
Run: python -I gen_split_netlists.py
"""
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIM = os.path.join(ROOT, "Simulation", "eda_export")
sys.path.insert(0, SIM)
from merge_boards import parse_protel2  # noqa: E402

PART = os.path.join(HERE, "partitions")
OUT = os.path.join(HERE, "split_netlists")
os.makedirs(OUT, exist_ok=True)
PWR_ORDER = ["GND", "+5V", "+VLED"]
# 64-pin header power pin assignment (measured on physical boards)
POWER_PINS = {}
for p in range(1, 5):
    POWER_PINS[p] = "GND"
for p in range(5, 9):
    POWER_PINS[p] = "+5V"
for p in range(9, 11):
    POWER_PINS[p] = "+VLED"


def parse_blocks(path):
    """Return (comp_blocks dict ref->lines, net_blocks list (name, [(ref,pin,rest)]))."""
    text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    lines = text.split("\n")
    comps, nets = {}, []
    i = 0
    n = len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            j = i + 1
            while j < n and lines[j].strip() != "]":
                j += 1
            block = lines[i + 1:j]  # verbatim key/value lines
            ref = ""
            for k in range(len(block) - 1):
                if block[k].strip() == "DESIGNATOR":
                    ref = block[k + 1].strip()
                    break
            if ref:
                comps[ref] = block
            i = j + 1
        elif s == "(":
            name = lines[i + 1].strip() if i + 1 < n else ""
            j = i + 2
            pins = []
            while j < n and lines[j].strip() != ")":
                tok = lines[j].strip().split()
                if tok and "-" in tok[0]:
                    rp = tok[0]
                    k = rp.index("-")
                    pins.append((rp[:k], rp[k + 1:], " ".join(tok[1:]) or "Passive"))
                j += 1
            nets.append((name, pins))
            i = j + 1
        else:
            i += 1
    return comps, nets


def write_board(path, comp_blocks, nets, assigned, conn_name, conn_signals):
    out = ["PROTEL NETLIST 2.0"]
    for ref in sorted(assigned):
        blk = comp_blocks.get(ref)
        if not blk:
            continue
        out.append("[")
        out.extend(blk)
        out.append("]")
    # connector component (minimal fields; parser reads key/value pairs)
    out += ["[", "DESIGNATOR", conn_name, "FOOTPRINT",
            "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2",
            "PARTTYPE", "Connector_Generic:Conn_02x32", "]"]
    for name, pins in nets:
        keep = [(r, p, rest) for r, p, rest in pins if r in assigned]
        extra = []
        if name in POWER_PINS.values():
            for pn, net in POWER_PINS.items():
                if net == name:
                    extra.append((conn_name, str(pn), "Conn_02x32-P%s Passive" % pn))
        elif name in conn_signals:
            pn = conn_signals[name]
            extra.append((conn_name, str(pn), "Conn_02x32-P%s Passive" % pn))
        allp = keep + extra
        if not allp:
            continue
        out += ["(", name]
        for r, p, rest in sorted(allp):
            out.append("%s-%s %s" % (r, p, rest))
        out.append(")")
    open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")


def main():
    manifest = {}
    for fn in sorted(f for f in os.listdir(PART) if f.endswith("_final.json")):
        p = json.load(open(os.path.join(PART, fn), encoding="utf-8"))
        cache = {}
        for src in p["source_boards"]:
            cache[src] = parse_blocks(os.path.join(SIM, "boards", src + ".txt"))
        for nb in p["new_boards"]:
            assigned = set(nb["members"])
            comp_blocks, nets = cache[nb["source"]]
            # connector signals: assign pin 11.. to each pin_net (up to 54)
            signals = [n for n in nb["pin_nets"]
                       if n not in POWER_PINS.values() and not n.startswith("$")]
            conn_signals = {}
            for i, n in enumerate(signals[:54]):
                conn_signals[n] = 11 + i
            conn_name = "J_" + nb["name"].split("_")[0].replace("-", "")
            dest = os.path.join(OUT, nb["name"] + ".txt")
            write_board(dest, comp_blocks, nets, assigned, conn_name, conn_signals)
            manifest[nb["name"]] = {
                "source": nb["source"], "file": os.path.basename(dest),
                "connectors": nb["headers"], "signal_nets": nb["signal_nets"],
            }
    json.dump(manifest, open(os.path.join(HERE, "split_manifest.json"), "w",
                             encoding="utf-8"), ensure_ascii=False, indent=1)
    print("generated", len(manifest), "split netlists")


if __name__ == "__main__":
    main()
