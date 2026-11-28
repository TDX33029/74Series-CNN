#!/usr/bin/env python3
"""为每块待修板生成工单 JSON，供子代理直接读取执行。

数据来源（权威，不反推）：
  plans/<板名>/sch_build_result.json -> newBoardName（EDA 板名）、logicPage（逻辑页 UUID）
  plans/<板名>/plan_input.json       -> members、pin_nets
  split_netlists/<板名>.txt          -> J_B* 的 64 脚网络（权威接线依据）
  .work_20261128/boards.json         -> board 名 -> 原理图 UUID / PCB
  .work_20261128/pages*.json         -> 原理图 UUID -> 页面列表
  .work_20261128/enets/*.enet        -> 页面上现有连接器位号（要删的）

用法:
  python -I gen_work_orders.py [--out reports/WORK_ORDER]
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
WORK = os.path.abspath(os.path.join(ROOT, "..", "..", ".work_20261128"))


def parse_protel(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    start = [i for i, l in enumerate(lines) if l.strip() == "("]
    if not start:
        return None
    auth = {}
    cur = None
    for l in lines[start[0]:]:
        s = l.strip()
        if s == "(":
            cur = {"name": None, "pins": []}
        elif s == ")":
            if cur and cur["name"]:
                for r, p in cur["pins"]:
                    auth[(r, p)] = cur["name"]
            cur = None
        elif cur is not None:
            if cur["name"] is None:
                cur["name"] = s
            elif s:
                m = re.match(r"^(\S+)-(\S+)\s", s)
                if m:
                    cur["pins"].append((m.group(1), m.group(2)))
    return auth


def parse_enet(path):
    en = json.load(open(path, encoding="utf-8"))
    live = {}
    for _uid, c in en["components"].items():
        des = c["props"].get("Designator")
        if not des:
            continue
        for pn, pi in (c.get("pinInfoMap") or {}).items():
            live[(des, pn)] = pi.get("net") or ""
    return live


def newest_pages_json():
    cands = sorted(glob.glob(os.path.join(WORK, "pages*.json")),
                   key=lambda p: (os.path.getmtime(p), len(open(p, encoding='utf-8', errors='ignore').read())))
    return cands[-1] if cands else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "reports", "WORK_ORDER"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    # board 名（EDA）-> {schUuid, pcbName}
    boards = {}
    bp = os.path.join(WORK, "boards.json")
    if os.path.exists(bp):
        raw = open(bp, encoding="utf-8").read()
        i = raw.find("{")
        data = json.JSONDecoder().raw_decode(raw, i)[0]
        for b in (data.get("result") or {}).get("boards") or []:
            boards[b.get("name") or ""] = {
                "schUuid": b.get("schematicUuid") or "",
                "pcbName": b.get("pcbName") or "",
                "pcbUuid": b.get("pcbUuid") or "",
            }

    # schUuid -> [(pageName, pageUuid)]
    sch_pages = collections.defaultdict(list)
    pj = newest_pages_json()
    if pj:
        raw = open(pj, encoding="utf-8").read()
        i = raw.find("{")
        data = json.JSONDecoder().raw_decode(raw, i)[0]
        for p in (data.get("result") or {}).get("pages") or []:
            sch_pages[p["parentSchematicUuid"]].append((p["name"], p["uuid"]))

    enets_dir = os.path.join(WORK, "enets")
    made, skipped = 0, []
    for br in sorted(glob.glob(os.path.join(ROOT, "plans", "*", "sch_build_result.json"))):
        plan = os.path.basename(os.path.dirname(br))
        build = json.load(open(br, encoding="utf-8"))
        eda_name = build.get("newBoardName") or ""
        logic_page = build.get("logicPage") or ""

        nl = os.path.join(ROOT, "split_netlists", plan + ".txt")
        if not os.path.exists(nl):
            skipped.append((plan, "no netlist"))
            continue
        auth = parse_protel(nl)
        if auth is None:
            skipped.append((plan, "netlist unparsable"))
            continue
        jb_list = sorted({r for r, _ in auth if r.startswith("J_B")})
        if not jb_list:
            skipped.append((plan, "no J_B* in netlist"))
            continue
        jb = jb_list[0]

        b = boards.get(eda_name) or {}
        pages = sch_pages.get(b.get("schUuid") or "", [])
        if not pages and logic_page:
            pages = [("(logic)", logic_page)]

        # 连接器页：名字含 conn 的页
        conn_page = None
        for nm, uu in pages:
            if "conn" in nm.lower():
                conn_page = uu
                break
        if conn_page is None:
            conn_page = pages[0][1] if pages else logic_page

        # 64 脚
        pins = []
        for (r, p), n in auth.items():
            if r != jb:
                continue
            kind = "gnd" if n == "GND" else ("power" if n in ("+5V", "+VLED") else "net_label")
            pins.append({"pin": p, "net": n, "kind": kind})
        pins.sort(key=lambda x: int(x["pin"]) if x["pin"].isdigit() else 999)

        # 现有旧连接器
        old = []
        snap = os.path.join(enets_dir, plan + ".enet")
        if os.path.exists(snap):
            live = parse_enet(snap)
            old = sorted({r for r, _ in live if r.startswith("J") and not r.startswith("J_B")})

        order = {
            "board": plan,
            "edaBoardName": eda_name,
            "pcbName": b.get("pcbName") or "",
            "schematicUuid": b.get("schUuid") or "",
            "schematics": [{"name": nm, "uuid": uu} for nm, uu in pages],
            "connectorPage": conn_page,
            "logicPage": logic_page,
            "oldConnectors": old,
            "newConnector": jb,
            "pinCount": len(pins),
            "pins": pins,
        }
        json.dump(order, open(os.path.join(a.out, "WORK_ORDER_%s.json" % plan), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        made += 1

    print(f"work orders written: {made}")
    for s in skipped:
        print("SKIP", s)


if __name__ == "__main__":
    main()
