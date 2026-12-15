import json, collections

d = json.load(open(r".work_conn_20261213/io50/pin_compare_raw.json", encoding="utf-8"))
orig, cur = d["orig"], d["cur"]
def norm(n): return (n or "").strip()
def plain(p): return {k: norm(v) for k, v in p.items()}
def swapped(p):
    out = {}
    for k, v in p.items():
        n = int(k)
        out[str(n + 1) if n % 2 == 1 else n - 1] = norm(v)
    return out

def verdict(op, cp):
    if op == cp: return "SAME"
    if swapped(op) == cp: return "SWAP"
    # partial: fraction matching under swap vs same
    same = sum(1 for k in op if op[k] == cp.get(k))
    sw = swapped(op); swc = sum(1 for k in sw if sw[k] == cp.get(k))
    return f"MIXED(same={same}/64 swap={swc}/64 seteq={collections.Counter(op.values())==collections.Counter(cp.values())})"

print("== direct boards ==")
direct = ["B01_SUPERVISOR", "B02_TIMING"] + [f"B03-{i}_MEMORY" for i in range(1, 9)] + \
         ["B11-1_BUSFAB", "B11-2_BUSFAB", "B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO"]
for b in direct:
    odes = next(iter(orig[b]))
    print(f" {b:20s} {verdict(plain(orig[b][odes]), plain(cur[b]))}")

print("\n== B04 group net-multiset (signal) ==")
oset = collections.Counter()
for b in [f"B04-{i}_CONV1" for i in range(1, 7)]:
    for des, pins in orig.get(b, {}).items():
        for n in plain(pins).values(): oset[n] += 1
cset = collections.Counter()
for des in sorted(cur):
    if des.startswith("B04R"):
        for n in plain(cur[des]).values(): cset[n] += 1
for label, dd in (("only-in-orig", oset - cset), ("only-in-cur", cset - oset)):
    sig = {n: c for n, c in dd.items() if n not in ("GND", "+5V", "+VLED")}
    print(f" {label}: signal pins={sum(sig.values())} nets={len(sig)} eg={dict(list(sig.items())[:12])}")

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
    per_member = {}
    for b in members:
        for des, pins in orig.get(b, {}).items():
            for n in plain(pins).values(): oc[n] += 1
            per_member[(b, des)] = plain(pins)
    cc = collections.Counter(plain(cur[ext]).values())
    extra = {n: c for n, c in cc.items() if oc.get(n, 0) == 0 and n not in ("GND", "+5V", "+VLED")}
    cp = plain(cur[ext])
    src_hits = []
    for (b, des), op in per_member.items():
        if op == cp: src_hits.append((b, des, "SAME"))
        elif swapped(op) == cp: src_hits.append((b, des, "SWAP"))
    print(f" {ext}: cur-extra-signal={extra} exact-src={src_hits}")

print("\n== per-connector detail for MIXED direct boards (pin-level diff lists, swap-aware) ==")
for b in direct:
    odes = next(iter(orig[b]))
    op, cp = plain(orig[b][odes]), plain(cur[b])
    v = verdict(op, cp)
    if v.startswith("MIXED"):
        sw = swapped(op)
        bad = [(k, op[k], cp.get(k)) for k in sorted(op, key=int) if sw.get(k) != cp.get(k)]
        print(f" {b} residual-after-swap diffs={len(bad)} pins:", [k for k,_,_ in bad][:20])
print("COMPARE4-DONE")
