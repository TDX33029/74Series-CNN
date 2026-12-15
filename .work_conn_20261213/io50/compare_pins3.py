import json, collections

d = json.load(open(r".work_conn_20261213/io50/pin_compare_raw.json", encoding="utf-8"))
orig, cur = d["orig"], d["cur"]

def norm(net): return (net or "").strip()
def swapped(pins):
    out = {}
    for k, v in pins.items():
        n = int(k)
        out[str(n + 1) if n % 2 == 1 else n - 1] = norm(v)
    return out
def plain(pins):
    return {k: norm(v) for k, v in pins.items()}

print("== direct boards (same-position OR adjacent-swap) ==")
direct = ["B01_SUPERVISOR", "B02_TIMING"] + [f"B03-{i}_MEMORY" for i in range(1, 9)] + \
         ["B11-1_BUSFAB", "B11-2_BUSFAB", "B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO"]
for b in direct:
    odes = next(iter(orig[b]))
    op, cp = plain(orig[b][odes]), plain(cur[b])
    same = sum(1 for k in op if op[k] == cp.get(k))
    sw = swapped(op)
    swc = sum(1 for k in sw if sw[k] == cp.get(k))
    seteq = collections.Counter(op.values()) == collections.Counter(cp.values())
    flag = "SAME" if same == 64 else ("SWAP" if swc == 64 else "MIXED")
    print(f" {b:20s} same={same:2d} swap={swc:2d} seteq={seteq} -> {flag}")
    if flag == "MIXED":
        for k in sorted(op, key=lambda x: int(x)):
            if op[k] != cp.get(k) and sw.get(k) != cp.get(k):
                print(f"    pin {k}: orig={op[k]!r} cur={cp.get(k)!r}")

print("\n== B04 group (orig 6 boards vs cur 11 B04R) net-multiset ==")
oset = collections.Counter()
for b in [f"B04-{i}_CONV1" for i in range(1, 7)]:
    for des, pins in orig.get(b, {}).items():
        for n in plain(pins).values(): oset[n] += 1
cset = collections.Counter()
for des in sorted(cur):
    if des.startswith("B04R"):
        for n in plain(cur[des]).values(): cset[n] += 1
print(f" orig pins={sum(oset.values())} cur pins={sum(cset.values())}")
only_o = oset - cset; only_c = cset - oset
# power nets repeat per seat; separate them
for label, dd in (("only-orig", only_o), ("only-cur", only_c)):
    sig = {n: c for n, c in dd.items() if n not in ("GND", "+5V", "+VLED")}
    pwr = {n: c for n, c in dd.items() if n in ("GND", "+5V", "+VLED")}
    print(f" {label}: signal={dict(list(sig.items())[:20])} (n={sum(sig.values())}) power_delta={pwr}")

print("\n== EXT groups ==")
groups = {
    "B05_POOL1_EXT": ["B05-1_POOL1", "B05-2_POOL1"],
    "B06_CONV2_EXT": [f"B06-{i}_CONV2" for i in range(1, 8)],
    "B07_POOL2_EXT": ["B07-1_POOL2", "B07-2_POOL2"],
    "B08_FC1_EXT": [f"B08-{i}_FC1" for i in range(1, 7)],
    "B09_FC2_EXT": [f"B09-{i}_FC2" for i in range(1, 7)],
    "B10_ARGMAX_EXT": ["B10-1_ARGMAX", "B10-2_ARGMAX"],
}
for ext, members in groups.items():
    oc = collections.Counter()
    for b in members:
        for des, pins in orig.get(b, {}).items():
            for n in plain(pins).values(): oc[n] += 1
    cc = collections.Counter(plain(cur.get(ext, {})).values())
    extra = {n: c for n, c in cc.items() if oc.get(n, 0) == 0 and n not in ("GND", "+5V", "+VLED")}
    missing = {n: c for n, c in oc.items() if cc.get(n, 0) == 0 and n not in ("GND", "+5V", "+VLED")}
    print(f" {ext}: orig={sum(oc.values())} cur={sum(cc.values())} cur-extra-sig={extra} orig-sig-missing-from-cur={len(missing)} eg={dict(list(missing.items())[:8])}")

# per-seat pin-level for EXT: is cur EXT pinmap equal (same or swap) to ANY single orig member?
print("\n== EXT seat source identification ==")
for ext, members in groups.items():
    cp = plain(cur[ext])
    hits = []
    for b in members:
        for des, pins in orig.get(b, {}).items():
            op = plain(pins)
            if op == cp: hits.append((b, des, "SAME"))
            elif swapped(op) == cp: hits.append((b, des, "SWAP"))
    print(f" {ext}: exact-match orig seats: {hits}")
print("COMPARE3-DONE")
