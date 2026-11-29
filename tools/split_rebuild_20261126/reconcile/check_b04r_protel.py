#!/usr/bin/env python3
"""用渲染后立即导出的 Protel 网表核对 B04R 每板连通性。"""
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

AUTH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".work", "auth")
build = json.load(open(os.path.join(AUTH, "B04R_build.json"), encoding="utf-8"))
connmap = json.load(open(os.path.join(AUTH, "B04R_connmap.json"), encoding="utf-8"))


def parse(path):
    lines = [x.rstrip("\n") for x in open(path, encoding="utf-8", errors="replace")]
    comps = set()
    nets = {}
    i = 0
    while i < len(lines):
        if lines[i].strip() == "[":
            j = i + 1
            des = None
            while j < len(lines) and lines[j].strip() != "]":
                if lines[j].strip() == "DESIGNATOR" and j + 1 < len(lines):
                    des = lines[j + 1].strip()
                j += 1
            if des:
                comps.add(des)
            i = j + 1
            continue
        if lines[i].strip() == "(":
            j = i + 1
            nm = lines[j].strip() if j < len(lines) else ""
            j += 1
            members = set()
            while j < len(lines) and lines[j].strip() != ")":
                m = re.match(r"^([A-Za-z0-9_?]+)-(\d+)\s", lines[j])
                if m:
                    members.add((m.group(1), m.group(2)))
                j += 1
            nets[nm] = members
            i = j + 1
            continue
        i += 1
    return comps, nets


def norm(n):
    return n


for bno in range(1, 12):
    path = os.path.join(AUTH, "netlist_B04R_b%d.net" % bno)
    if not os.path.exists(path):
        print("board %d NO PROTEL" % bno)
        continue
    comps, pnets = parse(path)
    b = build["boards"][bno - 1]
    want = {x["ref"] for x in b["front"] + b["back"]} | {"J1"}
    print("board %d comps=%d/%d nets=%d" % (bno, len(comps), len(want), len(pnets)), end="")
    missc = sorted(want - comps)
    extrac = sorted(comps - want)
    # build pin -> net
    exp = {}
    for nm, mem in b["nets"].items():
        for r, p in mem:
            exp[(r, str(p))] = nm
    # Protel pin -> net
    act = {}
    for nm, mem in pnets.items():
        for k in mem:
            act[k] = nm
    missp = [k for k in exp if k not in act]
    # 组等价（忽略层级前缀）
    exp2act = {}
    for k, v in exp.items():
        if k in act:
            exp2act.setdefault(v, set()).add(act[k])
    split = [(k, sorted(v)) for k, v in exp2act.items() if len(v) > 1]
    act2exp = {}
    for k, v in act.items():
        if k in exp:
            act2exp.setdefault(v, set()).add(exp[k])
    merge = [(k, sorted(v)) for k, v in act2exp.items() if len(v) > 1]

    # J1 针表核对：connmap pin -> 外部网名；Protel 里 J1 所在网必须同名/后缀
    jbad = []
    for pin, nm in connmap["boards"][bno - 1]["pinmap"].items():
        k = ("J1", str(pin))
        if k not in act:
            jbad.append((pin, nm, "missing"))
        elif not (act[k] == nm or act[k].endswith("/" + nm)):
            jbad.append((pin, nm, act[k]))
    # 未映射的 J1 信号脚不应有信号网（电源脚除外）
    junk = []
    for nm, mem in pnets.items():
        for r, p in mem:
            if r == "J1" and p not in connmap["boards"][bno - 1]["pinmap"]:
                junk.append((p, nm))

    ok = not missc and not extrac and not missp and not split and not merge and not jbad and not junk
    print("  missC=%d extraC=%s missP=%d split=%d merge=%d jbad=%d junk=%d  %s"
          % (len(missc), extrac[:4], len(missp), len(split), len(merge), len(jbad), len(junk),
             "PASS" if ok else "FAIL"))
    if not ok:
        print("    missC", missc[:5], "extraC", extrac[:5], "missP", missp[:5])
        print("    split", split[:3], "merge", merge[:3])
        print("    jbad", jbad[:5], "junk", junk[:5])
