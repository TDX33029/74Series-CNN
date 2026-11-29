import json, collections

nj = json.load(open(r".work\auth\b1_native_netlist.json", encoding="utf-8"))
b = json.load(open(r".work\auth\B04R_build.json", encoding="utf-8"))["boards"][0]

# native components keyed by Unique ID (uid); designator in props
native = {}
for uid, c in nj["components"].items():
    d = c["props"].get("Designator")
    if d:
        native[d] = c

print("native comps", len(native))
# expected pin net from build
exp = {}
for n, mem in b["nets"].items():
    for r, p in mem:
        exp[(r, str(p))] = n
# actual from native
act = {}
for d, c in native.items():
    for p, info in c["pinInfoMap"].items():
        act[(d, str(p))] = info.get("net") or ""
print("exp pins", len(exp), "act pins", len(act))
missing = [(k, v) for k, v in exp.items() if k not in act]
print("missing pins", len(missing), missing[:10])
extra = [k for k in act if k not in exp]
print("extra pins", len(extra), extra[:10])
mis = [(k, exp[k], act[k]) for k in exp if k in act and exp[k] != act[k]]
print("net mismatch", len(mis))
for m in mis[:20]:
    print("MIS", m)
# native net groups vs expected
