#!/usr/bin/env python3
"""离线核对某块 B04R 板的原生网表连通性。"""
import json
import sys
import os

AUTH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".work", "auth")
bno = int(sys.argv[1])
n = json.load(open(os.path.join(AUTH, "b%d_native_netlist.json" % bno), encoding="utf-8"))
b = json.load(open(os.path.join(AUTH, "B04R_build.json"), encoding="utf-8"))["boards"][bno - 1]

native = {c["props"]["Designator"]: c for c in n["components"].values() if c["props"].get("Designator")}
exp = {}
for nm, mem in b["nets"].items():
    for r, p in mem:
        exp[(r, str(p))] = nm
act = {}
for d, c in native.items():
    for p, info in c["pinInfoMap"].items():
        act[(d, str(p))] = info.get("net") or ""

print("board", bno, "native comps", len(native), "exp pins", len(exp), "act pins", len(act))
print("missing", len([k for k in exp if k not in act]))
print("extra", len([k for k in act if k not in exp]))
print("null act", sum(1 for k, v in act.items() if not v and k in exp))

exp2act = {}
for k, v in exp.items():
    if k in act:
        exp2act.setdefault(v, set()).add(act[k])
bad = [(k, sorted(v)) for k, v in exp2act.items() if len(v) > 1]
print("exp net split across act names", len(bad), bad[:5])

act2exp = {}
for k, v in act.items():
    if k in exp:
        act2exp.setdefault(v, set()).add(exp[k])
bad2 = [(k, sorted(v)) for k, v in act2exp.items() if len(v) > 1 and k not in ("GND", "+5V", "+VLED", "")]
print("act net merges exp names", len(bad2), bad2[:5])

# 逐脚名字不一致（允许层级前缀）
name_mis = [(k, exp[k], act[k]) for k in exp if k in act and exp[k] != act[k]
            and not act[k].endswith("/" + exp[k])]
print("name mismatch besides hierarchy prefix", len(name_mis), name_mis[:5])
if not bad and not bad2 and not [k for k in exp if k not in act] \
        and not [k for k in act if k not in exp and act[k]]:
    print("RESULT PASS")
else:
    print("RESULT FAIL")
