import json, collections

d = json.load(open(r".work_conn_20261213/io50/pin_compare_raw.json", encoding="utf-8"))
orig, cur = d["orig"], d["cur"]
def norm(n): return (n or "").strip()
def plain(p): return {int(k): norm(v) for k, v in p.items()}

def transform_variants(p):
    """Return candidate pinmaps under physical placement transforms of a 2x32 connector."""
    base = {i: plain(p)[i] for i in range(1, 65)}
    odd_rows = [base[i] for i in range(1, 65, 2)]
    even_rows = [base[i] for i in range(2, 65, 2)]
    variants = {}
    variants["identity"] = dict(base)
    # row swap (odd<->even content at same index)
    v = dict(base)
    for idx in range(32):
        v[2 * idx + 1] = even_rows[idx]
        v[2 * idx + 2] = odd_rows[idx]
    variants["rowswap"] = v
    # rotate 180: pin i -> 65-i
    variants["rot180"] = {i: base[65 - i] for i in range(1, 65)}
    # mirror across long axis (left-right flip within rows): odd idx j -> 31-j
    v = dict(base)
    for idx in range(32):
        v[2 * idx + 1] = odd_rows[31 - idx]
        v[2 * idx + 2] = even_rows[31 - idx]
    variants["flip_long"] = v
    # mirror across short axis (row swap + flip) = rot180? keep both
    v = dict(base)
    for idx in range(32):
        v[2 * idx + 1] = even_rows[31 - idx]
        v[2 * idx + 2] = odd_rows[31 - idx]
    variants["flip_short_rows"] = v
    # adjacent swap
    v = dict(base)
    for idx in range(32):
        v[2 * idx + 1] = base[2 * idx + 2]
        v[2 * idx + 2] = base[2 * idx + 1]
    variants["adjswap"] = v
    # shift along pins by k within combined numbering re-wrap? (rotation of numbering start)
    for k in (1, -1):
        variants[f"shift{k:+d}"] = {i: base[((i - 1 + k) % 64) + 1] for i in range(1, 65)}
    return variants

def verdict(op, cp):
    opm, cpm = plain(op), plain(cp)
    hits = [name for name, v in transform_variants(opm).items() if v == cpm]
    seteq = collections.Counter(opm.values()) == collections.Counter(cpm.values())
    return hits, seteq

print("== direct boards under placement transforms ==")
direct = ["B01_SUPERVISOR", "B02_TIMING"] + [f"B03-{i}_MEMORY" for i in range(1, 9)] + \
         ["B11-1_BUSFAB", "B11-2_BUSFAB", "B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO"]
for b in direct:
    odes = next(iter(orig[b]))
    hits, seteq = verdict(orig[b][odes], cur[b])
    print(f" {b:20s} hits={hits} seteq={seteq}")

print("\n== EXT exact-source under transforms ==")
groups = {
    "B05_POOL1_EXT": ["B05-1_POOL1", "B05-2_POOL1"],
    "B06_CONV2_EXT": [f"B06-{i}_CONV2" for i in range(1, 8)],
    "B07_POOL2_EXT": ["B07-1_POOL2", "B07-2_POOL2"],
    "B08_FC1_EXT": [f"B08-{i}_FC1" for i in range(1, 7)],
    "B09_FC2_EXT": [f"B09-{i}_FC2" for i in range(1, 7)],
    "B10_ARGMAX_EXT": ["B10-1_ARGMAX", "B10-2_ARGMAX"],
}
for ext, members in groups.items():
    cp = plain(cur[ext])
    hits = []
    for b in members:
        for des, pins in orig.get(b, {}).items():
            for name, v in transform_variants(plain(pins)).items():
                if v == cp: hits.append((b, des, name))
    print(f" {ext}: {hits}")

print("\n== B04: orig seat pairings under transforms (net multiset per seat) ==")
osets = {}
for b in [f"B04-{i}_CONV1" for i in range(1, 7)]:
    for des, pins in orig.get(b, {}).items():
        osets[(b, des)] = plain(pins)
csets = {des: plain(cur[des]) for des in sorted(cur) if des.startswith("B04R")}
for (b, des), op in sorted(osets.items()):
    ms = []
    oc = collections.Counter(op.values())
    for cdes, cp in csets.items():
        # signal-net multiset overlap
        cc = collections.Counter(cp.values())
        inter = sum((oc & cc).values())
        sig_inter = sum((oc & cc)[n] for n in (oc & cc) if n not in ("GND", "+5V", "+VLED"))
        ms.append((sig_inter, cdes))
    ms.sort(reverse=True)
    print(f" {b} {des}: best signal-overlap: {ms[:3]} (orig signal pins={sum(1 for n in op.values() if n not in ('GND','+5V','+VLED'))})")
print("COMPARE5-DONE")
