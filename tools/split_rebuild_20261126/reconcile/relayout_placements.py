#!/usr/bin/env python3
"""按器件真实 bbox 尺寸重排 composition 的 placements，消除器件间重叠。

背景：
  `gen_composition.py` 的 `make_geometry_module_components` 用固定 240×240
  网格摆件，但器件引脚相对偏移（相对 placement anchor）最大可达数百单位
  （28 脚 EPROM、20 脚 DIP 宽度 ~130，加上引脚长度后整体可达 ~300），
  于是相邻器件实际外框互相覆盖 -> compose 报
  `wire bridge <netA>//<netB>`（两个网被共线合并）。

做法：
  * 每个器件先求"实际占用框" = 其全部引脚坐标 + 原 bbox 的并集
    （相对当前 placement anchor 的偏移范围）
  * 按占用框高度分行（shelf packing）：从左往右排，放不下就换行
  * 行内 y 对齐到该行最高的顶边；整体留 40 raw 间隙，避免 flag 引线相撞
  * 只平移 anchor，器件内部引脚相对偏移保持不变（这样器件符号本身不变形）

用法：
  python -I -m reconcile.relayout_placements
输入：  v3_compositions_named/<board>.json
输出：  v3_compositions_laid/<board>.json
"""
from __future__ import annotations

import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
IN = os.path.join(ROOT, "v3_compositions_named")
OUT = os.path.join(ROOT, "v3_compositions_laid")

GRID = 5
GAP_X = 50
GAP_Y = 50
START_X = 110
START_Y = 110
MAX_X = 700           # 每行只放少量器件：给 flag 引线留出净空
MAX_Y = 1620          # y max 1652，留边


def snap(v):
    return int(round(float(v) / GRID) * GRID)


def extent(pl):
    """返回该器件的相对占用框 (dx0, dy0, dx1, dy1)，相对 placement anchor。"""
    ax, ay = float(pl["x"]), float(pl["y"])
    xs = [ax]
    ys = [ay]
    bb = pl.get("bbox") or {}
    for k in ("minX", "maxX"):
        if k in bb:
            xs.append(float(bb[k]))
    for k in ("minY", "maxY"):
        if k in bb:
            ys.append(float(bb[k]))
    for p in pl.get("pins") or []:
        xs.append(float(p.get("x", ax)))
        ys.append(float(p.get("y", ay)))
    return (min(xs) - ax, min(ys) - ay, max(xs) - ax, max(ys) - ay)


def main():
    os.makedirs(OUT, exist_ok=True)
    files = []
    for p in sorted(glob.glob(os.path.join(IN, "*.json"))):
        base = os.path.basename(p)
        if base.startswith("_") or os.path.getsize(p) == 0:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                json.load(f)
        except Exception:
            continue
        files.append(p)

    for path in files:
        board = os.path.basename(path)[:-5]
        doc = json.load(open(path, encoding="utf-8"))
        mod = doc["modules"][0]

        # 预计算每个 placement 的相对框 + 尺寸，并按"大件优先"排序以利行填充
        items = []
        for pl in mod["placements"]:
            dx0, dy0, dx1, dy1 = extent(pl)
            w = dx1 - dx0
            h = dy1 - dy0
            items.append({"pl": pl, "dx0": dx0, "dy0": dy0, "dx1": dx1,
                          "dy1": dy1, "w": w, "h": h})
        # 保持原有顺序（网表顺序，含连接器在后），只做行布局
        # 大件先排可以让行高更均匀、总行数更少（shelf packing 惯例）
        items.sort(key=lambda it: (-it["h"], -it["w"]))
        # 输出 placements 也按新顺序（大件在上），便于人工阅读
        mod["placements"] = [it["pl"] for it in items]
        curx = START_X
        cury = START_Y
        row_h = 0
        moved = 0
        for it in items:
            pl = it["pl"]
            w, h = it["w"], it["h"]
            if curx + w > MAX_X and curx > START_X:
                curx = START_X
                cury += row_h + GAP_Y
                row_h = 0
            # 新 anchor：让占用框左上角落在 (curx, cury)
            new_ax = snap(curx - it["dx0"])
            new_ay = snap(cury - it["dy0"])
            old_ax, old_ay = float(pl["x"]), float(pl["y"])
            ddx = new_ax - old_ax
            ddy = new_ay - old_ay
            if ddx or ddy:
                moved += 1
                pl["x"] = new_ax
                pl["y"] = new_ay
                bb = pl.get("bbox")
                if bb:
                    for k in ("minX", "maxX"):
                        if k in bb:
                            bb[k] = snap(float(bb[k]) + ddx)
                    for k in ("minY", "maxY"):
                        if k in bb:
                            bb[k] = snap(float(bb[k]) + ddy)
                for p in pl.get("pins") or []:
                    p["x"] = snap(float(p.get("x", old_ax)) + ddx)
                    p["y"] = snap(float(p.get("y", old_ay)) + ddy)
            # 把 bbox 扩成"真实占用框"（含引脚），否则下游按旧 bbox 判断间距
            # 会出现 gap=0 / gap<0 的器件重叠，进而让 flag 无处安放。
            bb = pl.setdefault("bbox", {})
            xsv = [float(p.get("x", pl["x"])) for p in pl.get("pins") or []]
            ysv = [float(p.get("y", pl["y"])) for p in pl.get("pins") or []]
            bb["minX"] = snap(min([float(pl["x"])] + xsv + [float(bb.get("minX", pl["x"]))]))
            bb["maxX"] = snap(max([float(pl["x"])] + xsv + [float(bb.get("maxX", pl["x"]))]))
            bb["minY"] = snap(min([float(pl["y"])] + ysv + [float(bb.get("minY", pl["y"]))]))
            bb["maxY"] = snap(max([float(pl["y"])] + ysv + [float(bb.get("maxY", pl["y"]))]))
            curx = snap(curx + w + GAP_X)
            row_h = max(row_h, h)

        # 同步 connectivity 里的引脚坐标
        pin_xy = {}
        for pl in mod["placements"]:
            pin_xy[pl["designator"]] = {
                str(p["number"]): (p["x"], p["y"]) for p in pl.get("pins") or []
            }
        for comp in doc["connectivity"]["components"]:
            for pin in comp.get("pins") or []:
                xy = pin_xy.get(comp.get("ref"), {}).get(str(pin.get("number")))
                if xy:
                    pin["x"], pin["y"] = xy

        # 重建 flags。
        # compose 的 wire-bridge 检测是"两段引线共线且相接即短路"，所以
        # 相邻器件的引线方向必须错开，否则 A 的右伸引线与 B 的左伸引线
        # 会在两者中间点接上。做法：同一行内器件按列序奇偶交替朝向
        # （偶数列朝左、奇数列朝右），相邻两件永远朝相反外侧，引线不会相遇。
        # 同时 offset=15（非 10 的整数倍）避开 DIP 引脚 10 单位间距。
        for mm in doc["modules"]:
            flags = []
            # 按行分组，行内排序后赋奇偶方向
            rows = {}
            for pl in mm["placements"]:
                bb = pl.get("bbox") or {}
                rows.setdefault(round(float(bb.get("minY", 0))), []).append(pl)
            side = {}
            for _, pls in rows.items():
                pls.sort(key=lambda p: float(p["bbox"].get("minX", 0)))
                for i, pl in enumerate(pls):
                    side[id(pl)] = "left" if i % 2 == 0 else "right"
            for pl in mm["placements"]:
                pinlist = pl.get("pins") or []
                if not pinlist:
                    continue
                direction = side.get(id(pl), "left")
                for pin in pinlist:
                    net = pin.get("net")
                    if not net:
                        continue
                    flags.append({
                        "net": net, "kind": "net_port_bi",
                        "pinX": pin.get("x"), "pinY": pin.get("y"),
                        "direction": direction, "offset": 15,
                        "anchor": {"type": "pin",
                                   "componentId": pl["primitiveId"],
                                   "pinNumber": pin.get("number"),
                                   "net": net},
                    })
            mm["flags"] = flags

        json.dump(doc, open(os.path.join(OUT, board + ".json"), "w",
                            encoding="utf-8", newline="\n"), ensure_ascii=False)
        ys = [float(p["y"]) for pl in mod["placements"] for p in pl.get("pins") or []]
        print("  %-22s comps=%3d moved=%3d ymax=%6.0f flags=%4d"
              % (board, len(mod["placements"]), moved,
                 max(ys) if ys else 0, len(mod["flags"])))

    print("\n共 %d 块板重排完成" % len(files))


if __name__ == "__main__":
    main()
