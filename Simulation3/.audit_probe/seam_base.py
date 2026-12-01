# -*- coding: utf-8 -*-
"""Independent seam audit (no reuse of connectivity/SEAMS.csv)."""
import os, re, json, collections

HERE = os.path.abspath(os.path.dirname(__file__))
S3 = os.path.dirname(HERE)

GROUPS = [
    ("B05", ["B05A-1_POOL1","B05A-2_POOL1","B05A-3_POOL1","B05A-4_POOL1"]),
    ("B06", ["B06A-%d_CONV2"%i for i in range(1,11)]),
    ("B07", ["B07A-%d_POOL2"%i for i in range(1,5)]),
    ("B08", ["B08A-%d_FC1"%i for i in range(1,13)]),
    ("B09", ["B09A-%d_FC2"%i for i in range(1,13)]),
    ("B10", ["B10A-%d_ARGMAX"%i for i in range(1,5)]),
]

def netfile(mod, board):
    d = os.path.join(S3, mod)
    for fn in os.listdir(d):
        if fn == board + ".net":
            return os.path.join(d, fn)
        if fn == board + ".PATCHED.net":
            return os.path.join(d, fn)
    return None

def parse(path):
    """return pin_net: {(ref,pin): net}"""
    txt = open(path, encoding="utf-8", errors="replace").read()
    # net sections start with "(\n<name>" and end with ")"
    pin_net = {}
    dup = collections.defaultdict(list)
    for m in re.finditer(r"\n\(\s*\n([^\n]*?)\s*\n(.*?)\n\)", txt, re.S):
        name = m.group(1).strip()
        body = m.group(2)
        if not name or name.startswith("$") is False and " " in name and "-" in name:
            pass
        pins = []
        for line in body.split("\n"):
            line = line.strip()
            if not line:
                continue
            tok = line.split()[0]
            if "-" not in tok:
                continue
            ref, pin = tok.rsplit("-", 1)
            if not re.match(r"^\d+$", pin):
                continue
            pins.append((ref, pin))
        if not pins:
            continue
        for r, p in pins:
            dup[(r,p)].append(name)
            pin_net[(r,p)] = name
    return pin_net, dup

def main():
    rows = []
    rail = ("GND","+5V","+VLED")
    for mod, boards in GROUPS:
        for i in range(len(boards)-1):
            up, lo = boards[i], boards[i+1]
            pu, _ = parse(netfile(mod, up))
            pl, _ = parse(netfile(mod, lo))
            ups = {p:n for (r,p),n in pu.items() if r=="J3"}
            los = {p:n for (r,p),n in pl.items() if r=="J1"}
            allp = sorted(set(ups)|set(los), key=lambda x:int(x))
            bad, miss, diff = [], [], []
            for p in [str(k) for k in range(1,61)]:
                a, b = ups.get(p), los.get(p)
                if a is None or b is None:
                    miss.append((p,a,b)); continue
                if a != b:
                    diff.append((p,a,b))
            # J2/J4 signal usage
            j24 = {}
            for ref in ("J2","J4"):
                nets = collections.Counter(n for (r,_),n in pu.items() if r==ref)
                sig = {n:c for n,c in nets.items() if n not in rail and not n.upper().startswith("SPARE")}
                j24[ref] = sig
            rows.append(dict(module=mod, upper=up, lower=lo,
                             n_up_pins=len(ups), n_lo_pins=len(los),
                             missing=len(miss), diff=len(diff),
                             allpins=len(allp),
                             j2_sig=len(j24["J2"]), j4_sig=len(j24["J4"]),
                             difflist=diff[:6], misslist=miss[:6]))
    print("%-4s %-16s %-16s %5s %5s %6s %6s %6s" % ("grp","upper","lower","upP","loP","miss","diff","all"))
    for r in rows:
        print("%-4s %-16s %-16s %5d %5d %6d %6d %6d  J2sig=%d J4sig=%d" % (
            r["module"], r["upper"], r["lower"], r["n_up_pins"], r["n_lo_pins"],
            r["missing"], r["diff"], r["allpins"], r["j2_sig"], r["j4_sig"]))
        if r["diff"]:
            print("      DIFF:", r["difflist"])
        if r["missing"]:
            print("      MISS:", r["misslist"])
    json.dump(rows, open(os.path.join(HERE,"seam_base.json"),"w"), ensure_ascii=False, indent=1)

main()
