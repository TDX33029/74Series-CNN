import sys, json, collections
sys.path.insert(0, r"D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\reconcile")
import br

s = br.ex("return await eda.sch_Netlist.getNetlist();", attempts=2, timeout=180)
nj = json.loads(s)
open(r".work\auth\b1_native_netlist.json", "w", encoding="utf-8").write(s)

b = json.load(open(r".work\auth\B04R_build.json", encoding="utf-8"))["boards"][0]
native = {}
for uid, c in nj["components"].items():
    d = c["props"].get("Designator")
    if d:
        native[d] = c

exp = {}
for n, mem in b["nets"].items():
    for r, p in mem:
        exp[(r, str(p))] = n
act = {}
for d, c in native.items():
    for p, info in c["pinInfoMap"].items():
        act[(d, str(p))] = info.get("net") or ""

print("native comps", len(native), "expected comps", len(b["front"]) + len(b["back"]) + 1)
print("exp pins", len(exp), "act pins", len(act))
missing = [(k, v) for k, v in exp.items() if k not in act]
extra = [k for k in act if k not in exp]
mis = [(k, exp[k], act[k]) for k in exp if k in act and exp[k] != act[k]]
print("missing pins", len(missing), missing[:10])
print("extra pins", len(extra), extra[:10])
print("net mismatch", len(mis))
for m in mis[:30]:
    print("MIS", m)
