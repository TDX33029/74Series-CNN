#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06R 生成离线布线模型 dump（只读，不碰 EDA）。

B01~B05：沿用 B06A 的实测 dump（布局未改）。
B06：沿用 B06A-6 dump，只把 4 个 30p 连接器焊盘的 net 换成 B06R_connmap_b6。
B07~B10：用 B06R_pcb_bN.json 的坐标 + pad_templates.json 的真实焊盘
+ B06R_build.json 的 pin->net + B06R_connmap_bN 的连接器 net 合成。

输出到 work/B06R_route/dumps/。
"""
import copy
import json
import math
import os

ROOT = r"D:\Document\tempPrj\74Series-CNN"
AUTH = os.path.join(ROOT, r"tools\split_rebuild_20261126\.work\auth")
B06 = os.path.join(ROOT, "work", "B06")
OUT = os.path.join(ROOT, "work", "B06R_route", "dumps")
PADT = json.load(open(os.path.join(AUTH, "pad_templates.json"), encoding="utf-8"))

OLD = {
    1: r".work_b05r_route_20261202\B06\B06A-1_CONV2_PCB_98341d5a.json",
    2: r".work_b05r_route_20261202\B06\B06A-2_CONV2_PCB_a3b857ff.json",
    3: r".work_b05r_route_20261202\B06\B06A-3_CONV2_PCB_44eee9c4.json",
    4: r".work_b05r_route_20261202\B06\B06A-4_CONV2_PCB_1384c5a1.json",
    5: r".work_b05r_route_20261202\B06\B06A-5_CONV2_PCB_b806cb66.json",
    6: r".work_b05r_route_20261202\B06\B06A-6_CONV2_PCB_0fe29fa6.json",
    7: r".work_b05r_route_20261202\B06\B06A-7_CONV2_PCB_66d58606.json",
    8: r".work_b05r_route_20261202\B06\B06A-8_CONV2_PCB_e7043881.json",
    9: r".work_b05r_route_20261202\B06\B06A-9_CONV2_PCB_02b7311a.json",
    10: r".work_b05r_route_20261202\B06\B06A-10_CONV2_PCB_dbab2452.json",
}

# connector component source for B07~B10
CONN_SRC = {7: 7, 8: 8, 9: 9, 10: 10, 6: 6}


def rot_pt(dx, dy, rot):
    r = math.radians(rot or 0)
    c, s = math.cos(r), math.sin(r)
    return dx * c - dy * s, dx * s + dy * c


def make_pad(comp, pnum, tpl, net):
    rot = comp.get("rotation", comp.get("rot", 0)) or 0
    x0, y0 = tpl["cx"], tpl["cy"]
    dx, dy = rot_pt(x0, y0, rot)
    w0, h0 = float(tpl["w"]), float(tpl["h"])
    if int(round(rot)) % 180 == 90:
        w, h = h0, w0
    else:
        w, h = w0, h0
    layer = tpl.get("layer", 1)
    if layer == 1 and comp["layer"] == 2:
        layer = 2
    elif layer == 12:
        layer = 12
    return {
        "padNumber": str(pnum), "net": net,
        "layer": layer, "x": comp["x"] + dx, "y": comp["y"] + dy,
        "width": w, "height": h, "rotation": rot,
        "shape": [tpl.get("shape", "RECT"), w0, h0, 0],
        "specialPad": [], "metallization": True,
    }


def make_comp(comp, pin_net):
    fp = comp["fp"]
    tpl = PADT[fp]["pads"]
    pads = []
    for pnum, t in tpl.items():
        net = pin_net.get((comp["ref"], str(pnum), ), "")
        pads.append(make_pad(comp, pnum, t, net))
    return {
        "primitiveId": "off_" + comp["ref"], "uniqueId": comp["ref"],
        "designator": comp["ref"], "name": fp, "device": fp,
        "layer": comp["layer"], "x": comp["x"], "y": comp["y"],
        "rotation": comp["rot"], "bbox": {
            "minX": comp["x"] - comp["w"] / 2.0,
            "minY": comp["y"] - comp["h"] / 2.0,
            "maxX": comp["x"] + comp["w"] / 2.0,
            "maxY": comp["y"] + comp["h"] / 2.0,
        },
        "pads": pads,
    }


def conn_comps_from_old(dump, connmap):
    comps = {c["designator"]: c for c in dump["components"] if c["designator"].startswith("J")}
    out = []
    for side, keys in (("up", ["J1", "J2"]), ("dn", ["J3", "J4"])):
        for k in keys:
            if k not in comps:
                continue
            c = copy.deepcopy(comps[k])
            # 连接器 pad 1..60 用 B06R map 覆盖；padNumber 是字符串
            mp = (connmap.get(side) or {}).get(k) or {}
            for p in c.get("pads", []):
                pn = str(p.get("padNumber"))
                if pn in mp:
                    p["net"] = mp[pn]
            out.append(c)
    return out


def base_template(bno):
    return json.load(open(os.path.join(ROOT, OLD[bno]), encoding="utf-8"))


def write_dump(bno, dump, name):
    dump["capturedAt"] = "offline-B06R-20261204"
    dump["componentsAvailability"] = "available"
    dump["routedLines"] = 0
    dump["copper"] = copy.deepcopy(base_template(bno)["copper"])
    for k in ("lines", "arcs", "vias", "pours", "poured", "regions", "fills"):
        if k in dump["copper"]:
            dump["copper"][k] = []
    out = os.path.join(OUT, name)
    json.dump(dump, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("written", out, "comps", len(dump["components"],
                                       ))


def main():
    os.makedirs(OUT, exist_ok=True)
    b = json.load(open(os.path.join(B06, "B06R_build.json"), encoding="utf-8"))
    # 1) B01~B05 原样；B06 只更新连接器
    for n in range(1, 7):
        d = base_template(n)
        if n == 6:
            cm = json.load(open(os.path.join(B06, "B06R_connmap_b6.json"), encoding="utf-8"))
            newc = conn_comps_from_old(base_template(6), cm)
            oldc = {c["designator"]: c for c in d["components"] if c["designator"].startswith("J")}
            # 保持顺序：把旧 J 换成新 J
            d["components"] = [c for c in d["components"] if not c["designator"].startswith("J")] + newc
        write_dump(n, d, "B06A-%d.json" % n)

    # 2) B07~B10 合成
    for n in range(7, 11):
        old = base_template(n)
        bd = b["boards"][n-1]
        pin_net = {}
        for net, pins in bd["nets"].items():
            for ref, pn in pins:
                pin_net[(ref, str(pn))] = net
        parts = json.load(open(os.path.join(B06, "B06R_pcb_b%d.json" % n), encoding="utf-8"))["parts"]
        comps = [make_comp(x, pin_net) for x in parts]
        cm = json.load(open(os.path.join(B06, "B06R_connmap_b%d.json" % n), encoding="utf-8"))
        comps += conn_comps_from_old(old, cm)
        d = {
            "components": comps,
            "componentsAvailability": "available",
            "outline": copy.deepcopy(old["outline"]),
            "silk": copy.deepcopy(old.get("silk", [])),
            "copperLayers": old.get("copperLayers", 6),
            "rules": copy.deepcopy(old.get("rules", {})),
            "copper": copy.deepcopy(old.get("copper", {})),
            "routedLines": 0,
            "capturedAt": "offline-B06R-20261204",
            "project": old.get("project", ""),
            "semanticSha256": "",
            "capture": copy.deepcopy(old.get("capture", {})),
            "availability": copy.deepcopy(old.get("availability", {})),
            "unsupported": copy.deepcopy(old.get("unsupported", {})),
        }
        write_dump(n, d, "B06R-%d.json" % n)


if __name__ == "__main__":
    main()
