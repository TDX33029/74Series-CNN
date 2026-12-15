import json, collections

d = json.load(open(r".work_conn_20261213/io50/pin_compare_raw.json", encoding="utf-8"))
orig, cur = d["orig"], d["cur"]

def norm(net):
    # strips; keep as-is otherwise
    return (net or "").strip()

def pinmap(pins):
    return {k: norm(v) for k, v in pins.items()}

# ---- direct board-to-board (same board name) ----
direct = ["B01_SUPERVISOR", "B02_TIMING", "B03-1_MEMORY", "B03-2_MEMORY", "B03-3_MEMORY", "B03-4_MEMORY",
          "B03-5_MEMORY", "B03-6_MEMORY", "B03-7_MEMORY", "B03-8_MEMORY",
          "B11-1_BUSFAB", "B11-2_BUSFAB", "B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO"]
print("== direct same-board pin compares ==")
for b in direct:
    if b not in orig or b not in cur:
        print(f" {b}: MISSING orig={b in orig} cur={b in cur}"); continue
    odes, cdes = next(iter(orig[b])), b
    op, cp = pinmap(orig[b][odes]), pinmap(cur[cdes])
    diffs = []
    for pn in sorted(set(op) | set(cp), key=lambda x: int(x) if x.isdigit() else 999):
        if op.get(pn, "") != cp.get(pn, ""):
            diffs.append((pn, op.get(pn, ""), cp.get(pn, "")))
    print(f" {b:22s} orig={odes:10s} pins={len(op)} diffs={len(diffs)}")
    for pn, o, c in diffs[:12]:
        print(f"    pin {pn:>2s}: orig={o!r} cur={c!r}")

# ---- B04 split: orig B04-1..6 vs cur B04R_CONV1-1..11 : net-set comparison (order differs by design) ----
print("\n== B04 group net-set compare ==")
orig_b04 = {}
for b in ["B04-1_CONV1", "B04-2_CONV1", "B04-3_CONV1", "B04-4_CONV1", "B04-5_CONV1", "B04-6_CONV1"]:
    for des, pins in orig.get(b, {}).items():
        orig_b04[b] = pinmap(pins)
cur_b04 = {}
for des in sorted(cur):
    if des.startswith("B04R"):
        cur_b04[des] = pinmap(cur[des])
oset = collections.Counter()
for pins in orig_b04.values():
    for n in pins.values(): oset[n] += 1
cset = collections.Counter()
for pins in cur_b04.values():
    for n in pins.values(): cset[n] += 1
only_o = oset - cset
only_c = cset - oset
print(f" orig B04 pins={sum(oset.values())} nets={len(oset)} | cur B04R pins={sum(cset.values())} nets={len(cset)}")
print(f" nets only in orig ({sum(only_o.values())} pins): {dict(list(only_o.items())[:25])}")
print(f" nets only in cur ({sum(only_c.values())} pins): {dict(list(only_c.items())[:25])}")
print(f" common nets: {len(set(oset) & set(cset))}")

# ---- EXT groups: orig subsets vs cur EXT single connector ----
print("\n== EXT group net-set compares ==")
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
            for n in pinmap(pins).values(): oc[n] += 1
    cc = collections.Counter(pinmap(cur.get(ext, {})).values())
    # pins that are in cur EXT must exist in orig group (with >= counts for signal nets; power nets repeat per board)
    sig_only_cur = {n: c for n, c in cc.items() if oc.get(n, 0) == 0}
    print(f" {ext}: orig pins={sum(oc.values())} cur pins={sum(cc.values())} cur-nets-not-in-orig={sig_only_cur}")
    # also which orig signal nets (non-power) are missing from cur
    miss = {n: c for n, c in oc.items() if cc.get(n, 0) == 0 and n not in ("GND", "+5V", "+VLED")}
    print(f"    orig signal nets absent from cur EXT: {len(miss)} e.g. {dict(list(miss.items())[:10])}")

# ---- POWER seat (new, no orig counterpart) summary ----
if "POWER" in cur:
    pp = pinmap(cur["POWER"])
    print("\nPOWER seat pin nets (first 16):", {k: pp[k] for k in list(pp)[:16]})
print("COMPARE2-DONE")
