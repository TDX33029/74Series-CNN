import json, collections

d = json.load(open(r".work_conn_20261213/io50/pin_compare_raw.json", encoding="utf-8"))
orig, cur = d["orig"], d["cur"]
def norm(n): return (n or "").strip()
def plain(p): return {int(k): norm(v) for k, v in p.items()}

# B03-1 detail
op = plain(orig["B03-1_MEMORY"]["J20201"]); cp = plain(cur["B03-1_MEMORY"])
print("B03-1 row-wise:")
for i in range(1, 65):
    if op[i] != cp[i]:
        pass
# check row swap on signal pins only (11..48), power pins 1-10 & 49-64 separately
def rowswap(p):
    out = dict(p)
    for idx in range(32):
        out[2*idx+1], out[2*idx+2] = p[2*idx+2], p[2*idx+1]
    return out
rs = rowswap(op)
sig_diff = [i for i in range(11, 49) if rs[i] != cp[i]]
pwr_diff = [i for i in list(range(1, 11)) + list(range(49, 65)) if rs[i] != cp[i]]
print(f" B03-1 after rowswap: signal(11-48) diffs={sig_diff}")
print(f" B03-1 after rowswap: power diffs={pwr_diff}")
for i in pwr_diff:
    print(f"   pin {i}: orig={op[i]!r} rowswap_orig={rs[i]!r} cur={cp[i]!r}")
print(" B03-1 cur power pins 1-10:", [cp[i] for i in range(1, 11)])
print(" B03-1 cur power pins 49-64:", [cp[i] for i in range(49, 65)])
print(" B03-1 orig power pins 49-64:", [op[i] for i in range(49, 65)])

print("\n== B04 pairing by signal multiset overlap (orig seat -> cur seats) ==")
osets = {}
for b in [f"B04-{i}_CONV1" for i in range(1, 7)]:
    for des, pins in orig.get(b, {}).items():
        osets[(b, des)] = plain(pins)
csets = {des: plain(cur[des]) for des in sorted(cur) if des.startswith("B04R")}
for (b, des), op2 in sorted(osets.items()):
    oc = collections.Counter(n for n in op2.values() if n not in ("GND", "+5V", "+VLED"))
    tot_o = sum(oc.values())
    rows = []
    for cdes, cp2 in csets.items():
        cc = collections.Counter(n for n in cp2.values() if n not in ("GND", "+5V", "+VLED"))
        inter = sum((oc & cc).values())
        rows.append((inter, cdes))
    rows.sort(reverse=True)
    print(f" {b} {des} (sig={tot_o}): {rows[:4]}")
# coverage: union of cur B04R signal nets vs orig union
OU = collections.Counter()
for op2 in osets.values():
    for n in op2.values():
        if n not in ("GND", "+5V", "+VLED"): OU[n] += 1
CU = collections.Counter()
for cp2 in csets.values():
    for n in cp2.values():
        if n not in ("GND", "+5V", "+VLED"): CU[n] += 1
print(f"\nB04 union: orig sig pins={sum(OU.values())} nets={len(OU)} | cur sig pins={sum(CU.values())} nets={len(CU)}")
print(" only-orig nets:", {n: c for n, c in (OU - CU).items()})
print(" only-cur nets (count):", len(CU - OU), "pins:", sum((CU - OU).values()))
print("COMPARE6-DONE")
