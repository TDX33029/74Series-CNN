#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 B06R 离线 build / ledroles / 重拆 manifest。

- 保留 B06A 十板、19 槽、B06A-1~10 顺序；
- 不新增 64p；B06-5 源 64p J20505 删除（其 41 个信号网都在 B06A 已有网中）；
- B06-5 的 110 个器件按 b06_partition_best.json 落到 B07~B10；
- B06-5 与 B06A 的 10 个重号位号改名，避免焊盘/网表重号。
"""
import json, os, re, sys, collections, shutil
sys.path.insert(0, os.path.dirname(__file__))
import b06_partition as bp

ROOT = bp.ROOT
BUILD = bp.BUILD
SRC = bp.SRC
BEST = os.path.join(bp.OUT, "b06_partition_best.json")
NETLIST = os.path.join(ROOT, r"tools\B06_batch\data\B06-5_CONV2_netlist\B06-5_CONV2__S08_Conv2.net")
ROLES = os.path.join(ROOT, r"tools\split_rebuild_20261126\.work\auth\B06A_CONV2_ledroles.json")
OUT_BUILD = os.path.join(bp.OUT, "B06R_build.json")
OUT_ROLES = os.path.join(bp.OUT, "B06R_ledroles.json")
OUT_MANIFEST = os.path.join(bp.OUT, "B06R_manifest.json")

LIB = "0819f05c4eef4c71ace90d822a990e87"
LIB_IC = {
    "SN74HC161N": "dfc81979c339f613",
    "SN74HC688N": "2d28bd894dfd49c3",
    "CD74HC283E": "6e359f3b85236d9f",
    "SN74HC157N": "754cfb807f752b8f",
    "SN74HC04N": "006c0db9b82c1475",
}
LIB_Q = "19cbdd966f174763acafb09641d60f4c"
LIB_R = "65abbad5fa864933b552e0f016ece0db"
LIB_LED = "63d066375075417d84316cf0ed4f9148"

def parse_netlist_parts(path):
    txt = open(path, encoding="utf-8", errors="ignore").read()
    blocks = re.split(r"(?m)^\[\s*$", txt)[1:]
    out = {}
    for b in blocks:
        lines = [x.strip() for x in b.splitlines()]
        def val(key):
            if key in lines:
                i = lines.index(key)
                return lines[i+1] if i+1 < len(lines) else ""
            return ""
        des, fp, pt = val("DESIGNATOR"), val("FOOTPRINT"), val("PARTTYPE")
        if des:
            out[des] = {"part": pt, "fp": fp}
    return out

def main():
    B, S, c1, c2 = bp.load()
    src = {c["des"]: c for c in S["comps"]}
    units, _ = bp.build_units(B, S, c1, c2)[1:]
    best = json.load(open(BEST, encoding="utf-8"))
    assign = best["assign"]
    parts = parse_netlist_parts(NETLIST)

    # 1) 重号位号改名
    existing = {x["ref"] for b in B["boards"] for x in b["front"] + b["back"]}
    all_new = set(); rename = {}
    for u in units:
        for d in u["devs"]:
            if d not in existing:
                new = d
            else:
                new = d + "_B5"
                while new in existing or new in all_new:
                    new += "x"
                rename[d] = new
            all_new.add(new)
    if len(all_new) != 110:
        raise RuntimeError("new refs %d != 110" % len(all_new))
    print("renamed", rename)

    # 2) 深拷贝，添加器件与网
    B2 = json.loads(json.dumps(B))
    bno_to_board = {i+1: b for i, b in enumerate(B2["boards"])}
    # map best group Bxx -> board
    ref_to_unit = {d: u for u in units for d in u["devs"]}
    roles = json.load(open(ROLES, encoding="utf-8"))
    new_roles = {str(i): {} for i in range(1, 11)}
    for k, v in roles.items():
        new_roles[k] = dict(v)

    def net_name(n):
        if not n:
            return ""
        if n.startswith("$"):
            return "B06-5_CONV2::" + n
        return n

    def new_ref(d):
        return rename.get(d, d)

    def dev_kind(d):
        if d.startswith("U"):
            return "IC"
        if d.startswith("LED"):
            return "LED"
        if d.startswith("Q"):
            return "Q"
        if d.startswith("R"):
            return "R"
        return "?"

    def lib_for(d):
        if d.startswith("U"):
            part = parts.get(d, {}).get("part", "")
            return LIB_IC.get(part, ""), part
        if d.startswith("Q"):
            return LIB_Q, parts.get(d, {}).get("part", "")
        if d.startswith("R"):
            return LIB_R, parts.get(d, {}).get("part", "")
        if d.startswith("LED"):
            return LIB_LED, parts.get(d, {}).get("part", "")
        return "", ""

    # 3) 角色（B06-5 LED 驱动）
    for u in units:
        if u["kind"] != "DRV":
            continue
        led = u["devs"][0]
        if not led.startswith("LED"):
            led = next((d for d in u["devs"] if d.startswith("LED")), None)
        if not led:
            continue
        q = next((d for d in u["devs"] if d.startswith("Q")), None)
        rs = [d for d in u["devs"] if d.startswith("R")]
        if not q or len(rs) < 2:
            continue
        qnets = {p["n"]: p.get("net", "") for p in src[q]["pins"]}
        base_net = qnets.get("1", "")
        coll_net = qnets.get("3", "")
        led_nets = [p.get("net", "") for p in src[led]["pins"]]
        anode_net = next((n for n in led_nets if n and n != coll_net), "")
        rbase = next((r for r in rs if any(p.get("net", "") == base_net for p in src[r]["pins"])), rs[0])
        rled = next((r for r in rs if any(p.get("net", "") == anode_net for p in src[r]["pins"])), rs[1] if len(rs) > 1 else rs[0])
        sig_net = ""
        for p in src[rbase]["pins"]:
            if p.get("net", "") and p.get("net", "") != base_net:
                sig_net = p.get("net", "")
                break
        # board number from best assignment
        board_no = int(assign[u["id"]][1:])
        new_roles[str(board_no)][new_ref(led)] = {
            "led": new_ref(led), "q": new_ref(q),
            "rled": new_ref(rled), "rled_rot": 90,
            "rbase": new_ref(rbase), "rbase_rot": 90,
            "led_anode_net": net_name(anode_net),
            "qbase_net": net_name(base_net),
            "qcoll_net": net_name(coll_net),
            "sig_net": net_name(sig_net),
        }

    # 4) 添加器件
    for u in units:
        b = bno_to_board[int(assign[u["id"]][1:])]
        for d in u["devs"]:
            c = src[d]
            kind = dev_kind(d)
            lib, part = lib_for(d)
            entry = {
                "ref": new_ref(d), "kind": kind, "fp": c["fp"],
                "cname": part, "board": "B06-5_CONV2",
                "npin": len(c["pins"]), "lib_uuid": lib, "lib": LIB,
            }
            # 背面驱动件的 anchor，优先取所属 LED
            if kind in ("Q", "R") and u["kind"] == "DRV":
                led = next((x for x in u["devs"] if x.startswith("LED")), None)
                if led:
                    entry["anchor_led"] = new_ref(led)
            if kind in ("IC", "LED"):
                b["front"].append(entry)
            else:
                b["back"].append(entry)
            for p in c["pins"]:
                n = net_name(p.get("net", ""))
                # 电源脚也必须写入（A4：不丢引脚；GND/+5V/+VLED 后续铺铜连通）
                if n:
                    b["nets"].setdefault(n, []).append([new_ref(d), p["n"]])
        # 记录来源/数量
    for b in B2["boards"]:
        b["n_devs"] = len(b["front"]) + len(b["back"])
        if any(x.get("board") == "B06-5_CONV2" for x in b["front"] + b["back"]):
            if "B06-5_CONV2" not in b.get("src_boards", []):
                b.setdefault("src_boards", []).append("B06-5_CONV2")

    # 5) 重算九道接缝
    def seam_counts(build):
        counts = []
        for i in range(1, len(build["boards"])):
            left = set().union(*[set(b["nets"]) for b in build["boards"][:i]])
            right = set().union(*[set(b["nets"]) for b in build["boards"][i:]])
            counts.append(len((left & right) - bp.POWER))
        return counts
    B2["seams"] = seam_counts(B2)
    B2["max_seam"] = max(B2["seams"])
    # 同步 seam_up / seam_dn：板 i 的 dn 与板 i+1 的 up 必须是同一张网表
    seam_lists = []
    for i in range(1, len(B2["boards"])):
        left = set().union(*[set(b["nets"]) for b in B2["boards"][:i]])
        right = set().union(*[set(b["nets"]) for b in B2["boards"][i:]])
        nets = sorted((left & right) - bp.POWER)
        seam_lists.append(nets)
        B2["boards"][i-1]["seam_dn"] = list(nets)
        B2["boards"][i]["seam_up"] = list(nets)
    B2["boards"][0]["seam_up"] = []
    B2["boards"][-1]["seam_dn"] = []
    B2["seam_lists"] = seam_lists
    B2["group"] = "B06R"
    print("new seams", B2["seams"], "max", B2["max_seam"])
    print("devices", sum(b["n_devs"] for b in B2["boards"]), "boards",
          [b["n_devs"] for b in B2["boards"]])

    # 6) 保存
    json.dump(B2, open(OUT_BUILD, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(new_roles, open(OUT_ROLES, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    manifest = {
        "schema": "B06R_manifest_v1",
        "baseline_group": "B06A_CONV2",
        "source_board": "B06-5_CONV2",
        "n_boards": 10,
        "n_slots": 19,
        "source_devices_total": 111,
        "source_64p": "J20505",
        "source_64p_signal_nets": 41,
        "source_64p_signal_nets_all_present_in_b06a": True,
        "added_devices": 110,
        "removed_devices": ["J20505"],
        "total_devices": sum(b["n_devs"] for b in B2["boards"]),
        "renamed": rename,
        "assign": assign,
        "seams_before": B["seams"],
        "seams_after": B2["seams"],
        "seam_addition": [a-b for a, b in zip(B2["seams"], B["seams"])],
        "board_counts": [b["n_devs"] for b in B2["boards"]],
        "role_boards": {k: len(v) for k, v in new_roles.items()},
    }
    json.dump(manifest, open(OUT_MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("written", OUT_BUILD, OUT_ROLES, OUT_MANIFEST)

if __name__ == "__main__":
    main()
