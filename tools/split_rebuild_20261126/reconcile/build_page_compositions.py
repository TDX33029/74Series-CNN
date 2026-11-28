#!/usr/bin/env python3
"""把整板级 composition 切成**按页**的 compose 输入，供 `sch compose` 离线校验几何。

为什么需要它：
  v3_compositions_full/<board>.json 是整板粒度的（B08-5_FC1-2 有 33 器件 / 218 连接），
  而 v3_layout_final/<board>.json 已经把同一块板排成 4 页。
  直接拿整板 composition 喂 `sch compose` 会因为一页塞不下而报
  "marker geometry: 337 overlap(s)" —— 这是密度问题，不是数据错误。

  按页切分后，`sch compose --from <page.json> --out <plan.json>` 就能
  **在不碰 EDA 的前提下**逐页给出几何判决（标记重叠 / 越界 / 网表不一致）。

输入：
  v3_compositions_full/<board>.json   整板 connectivity（components/connections/nets/modules）
  v3_layout_final/<board>.json        按页 placements + 引脚相对偏移 + 目标网名

输出：
  v3_compositions_pages/<board>.p<idx>.json   compose 输入（schemaVersion:1）

用法：
  python -I reconcile/build_page_compositions.py --board B08-5_FC1-2
  python -I reconcile/build_page_compositions.py            # 全部 44 块板
"""
from __future__ import annotations

import argparse
import copy
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_compositions_full")
LAYOUT = os.path.join(ROOT, "v3_layout_final")
OUT = os.path.join(ROOT, "v3_compositions_pages")

PROJ = "86c1d8c59be2462ebb49fab075a5c297"
# A4 实测：`sch sheet-geometry` -> bbox [0,0 → 1170,825]
# titleBlock(hard keepout) -> [468,0 → 1170,198]
SHEET = {"minX": 0, "minY": 0, "maxX": 1170, "maxY": 825}
TITLE_KEEPOUT = {"minX": 468, "minY": 0, "maxX": 1170, "maxY": 198}
# 引脚坐标是引线外端；本体要从引脚端点往里缩 LEAD。
LEAD = 20
MIN_BODY = 20


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def snap(v):
    return int(round(float(v) / 5.0) * 5)


def build_board(path, document_id):
    board = os.path.basename(path)[:-5]
    src = json.load(open(path, encoding="utf-8"))
    layp = os.path.join(LAYOUT, board + ".json")
    if not os.path.isfile(layp):
        out("!! %s 缺少布局" % board)
        return []
    lay = json.load(open(layp, encoding="utf-8"))

    conn = src["connectivity"]
    comps = {c["ref"]: c for c in conn["components"]}
    nets = {n["id"]: n for n in conn["nets"]}
    byname = {}
    for n in conn["nets"]:
        byname.setdefault(n["name"], n["id"])

    made = []
    for pg in lay["pages"]:
        idx = pg["index"]
        devs = [pl["designator"] for pl in pg["placements"]]

        page_comps = []
        page_ids = set()
        for pl in pg["placements"]:
            ref = pl["designator"]
            c = comps.get(ref)
            if not c:
                out("  !! %s p%d 器件 %s 不在 connectivity 里" % (board, idx, ref))
                continue
            # 引脚必须用**本页布局坐标**，否则 compose 的标记避碰算不出来
            pin_rel = {str(p["number"]): p for p in pl["pins"]}
            pins = []
            for cp in c["pins"]:
                num = str(cp["number"])
                r = pin_rel.get(num)
                if not r:
                    out("  !! %s p%d %s 引脚 %s 缺布局几何"
                        % (board, idx, ref, num))
                    continue
                q = {"number": num, "name": cp.get("name", num),
                     "x": snap(pl["x"] + r["dx"]),
                     "y": snap(pl["y"] + r["dy"])}
                if cp.get("connectionState"):
                    q["connectionState"] = cp["connectionState"]
                if cp.get("noConnected"):
                    q["noConnected"] = True
                pins.append(q)
            nc = copy.deepcopy(c)
            nc["pins"] = pins
            page_comps.append(nc)
            page_ids.add(c["id"])

        page_conns = [x for x in conn["connections"]
                      if x["componentId"] in page_ids]

        used = {x["netId"] for x in page_conns}
        page_nets = [nets[i] for i in used if i in nets]

        # 有连接落在本页、却找不到对应 net 记录的，说明 connectivity 自相矛盾
        if len(page_nets) != len(used):
            out("  !! %s p%d 有 %d 个 netId 查不到名字"
                % (board, idx, len(used) - len(page_nets)))

        placements = []
        for pl in pg["placements"]:
            pins = []
            for p in pl["pins"]:
                d = {"number": str(p["number"]), "name": p.get("name", str(p["number"])),
                     "net": p.get("net") or "",
                     "x": snap(pl["x"] + p["dx"]),
                     "y": snap(pl["y"] + p["dy"])}
                pins.append(d)
            # 本体框 = **引脚端点范围向内缩 LEAD**。
            # EasyEDA 的引脚坐标是引线的**外端**，本体在引脚内侧；
            # 用引脚范围当本体会让引线方向判定失败
            # ("direction is not outward from its measured body")，
            # 两脚同轴的电阻更会退化成零高度框 ("invalid measured body")。
            pxs = [q["x"] for q in pins] or [snap(pl["x"])]
            pys = [q["y"] for q in pins] or [snap(pl["y"])]
            bx0, bx1 = min(pxs) + LEAD, max(pxs) - LEAD
            by0, by1 = min(pys) + LEAD, max(pys) - LEAD
            if bx1 - bx0 < MIN_BODY:      # 单列引脚（竖排 DIP 侧列）
                bx0, bx1 = snap(pl["x"]) - MIN_BODY // 2, snap(pl["x"]) + MIN_BODY // 2
            if by1 - by0 < MIN_BODY:
                by0, by1 = snap(pl["y"]) - MIN_BODY // 2, snap(pl["y"]) + MIN_BODY // 2
            placements.append({
                "primitiveId": "cmp-" + pl["designator"],
                "designator": pl["designator"],
                "x": snap(pl["x"]), "y": snap(pl["y"]),
                "rotation": 0, "mirror": False,
                "bbox": {"minX": bx0, "minY": by0, "maxX": bx1, "maxY": by1},
                "pins": pins,
            })

        # terminals：让 compose 自己算"最短且不撞"的引线，并错开标记长度。
        # 手写 flags 就要自己定 direction/offset，正是之前踩坑（共线短路）的地方。
        # 方向取引脚相对本体的外法向：DIP 左列朝左、右列朝右。
        terminals = []
        for pl in pg["placements"]:
            for p in pl["pins"]:
                net = p.get("net") or ""
                if not net or net.startswith("NC_"):
                    continue
                terminals.append({
                    "designator": pl["designator"],
                    "pin": str(p["number"]),
                    "direction": "left" if float(p["dx"]) < 0 else "right",
                })

        mod_id = "module-%s-p%d" % (board, idx)
        doc = {
            "schemaVersion": 1,
            "connectionMode": "net-labels",
            "sheet": SHEET,
            "keepouts": [TITLE_KEEPOUT],
            "connectivity": {
                "schemaVersion": "1.4",
                "projectId": PROJ,
                "documentId": document_id,
                "components": page_comps,
                "connections": page_conns,
                "nets": page_nets,
                "modules": [{
                    "id": mod_id,
                    "name": "%s-p%d" % (board, idx),
                    "coreComponents": [c["id"] for c in page_comps],
                    "peripheralComponents": [],
                    "internalNets": sorted(used),
                    "ports": [],
                }],
                "issues": [],
            },
            "modules": [{
                "id": mod_id,
                "title": "%s 第%d页" % (board, idx + 1),
                "placements": placements,
                "wires": [],
                "flags": [],
                "terminals": terminals,
            }],
        }
        p = os.path.join(OUT, "%s.p%d.json" % (board, idx))
        json.dump(doc, open(p, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        made.append((board, idx, len(page_comps), len(page_conns), p))
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", default=None)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    if a.board:
        files = [os.path.join(SRC, a.board + ".json")]
    else:
        files = [p for p in sorted(glob.glob(os.path.join(SRC, "*.json")))
                 if not os.path.basename(p).startswith("_")
                 and os.path.getsize(p) > 0]

    tot = 0
    rows = []
    for f in files:
        board = os.path.basename(f)[:-5]
        # documentId 在 compose 里只是标识，落地时按真实页 uuid 覆盖
        made = build_board(f, "%s-page" % board)
        for b, idx, ncomp, nconn, p in made:
            rows.append((b, idx, ncomp, nconn))
        tot += len(made)

    out("%-22s %4s %5s %6s" % ("board", "page", "devs", "conns"))
    for b, idx, nc, nk in rows:
        out("%-22s %4d %5d %6d" % (b, idx, nc, nk))
    out("\n共 %d 页 composition -> %s" % (tot, OUT))


if __name__ == "__main__":
    main()
