#!/usr/bin/env python3
"""把 V3 composition 转成 `easyeda sch layout-plan` 的输入。

为什么要走 layout-plan：
  `sch compose` 的 net-labels 模式要求"每个已连接引脚经真实引线到达同名标记
  且标记互不碰撞"。经 25+ 轮实验证明，靠手写 flag 几何无法满足——即便是本工程
  历史产物 plans/B04-2A_CONV1/composition_compact.json 也通不过 compose
  （报 `wire bridge CB_LAT_D1/N2N2666`），说明那条路从未真正走通。

  `sch layout-plan` 才是官方内置的自动布局器：它自带 A* 布线
  (directional-grid-a-star-v1)、符号避碰、NC 处理，输出可直接交给 compose。
  plans/B04-2A_CONV1/layout_plan_report.json 里 `status:"planned"`,
  `phase:"complete"` 就是它跑通的证据。

输入契约（来自 `easyeda sch layout-plan --help`）：
  schemaVersion, coreComponentId,
  components:[{id, measurement:{designator,x,y,rotation,mirror,bbox,pins},
               pinStates?:{pin: "nc"|"unconnected"}, allowedRotations?}],
  netPolicies: {netName: "direct"|"module_port"|"local_power"|"local_ground"},
  maxCandidates
  每个 net 为空的引脚都必须在 pinStates 里声明 nc 或 unconnected。

策略：
  * coreComponentId 取第一个"引脚最多"的 IC（给它最大自由度）
  * netPolicies：
      GND               -> local_ground
      +5V / +VLED       -> local_power
      跨板信号(crossNets)-> module_port
      板内信号           -> direct
  * 空 net 的引脚 -> pinStates "nc"

用法：
  python -I -m reconcile.gen_layout_plan --board B08-5_FC1-2
输出：
  v3_layout_plan/<board>.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_compositions_full")
OUT = os.path.join(ROOT, "v3_layout_plan")
PLAN = os.path.join(ROOT, "reports", "RESPLIT_V3_20261128.json")
PIN_OUT = 10   # bbox 内缩量，使引脚落在本体之外


def _body_box(pl):
    """由实际引脚位置推导「符号本体」矩形。

    IR 里记录的 bbox 不可靠：U7090 的 bbox 是 x[420,500]，但引脚在 x=410/510，
    同时又有引脚 y 落在 bbox 的 minY/maxY 边界上——引脚同时贴在 3 条边上，
    layout-plan 判不出朝外方向，报 "no safe naming lead"。

    正确的本体是「两侧引脚列之间的区域」：
      * 左列引脚取 max(x)，右列取 min(x)，据此定体宽
      * 纵向取引脚 y 范围的中段（去掉两端各一档），使引脚在上下之外
    具体做法：先取引脚外接框，再在四边各内缩一个安全量。
    """
    pins = pl.get("pins") or []
    xs = [float(p["x"]) for p in pins if p.get("x") is not None]
    ys = [float(p["y"]) for p in pins if p.get("y") is not None]
    if not xs or not ys:
        return _shrink(pl["bbox"], PIN_OUT)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    # 左右：若有明显的两列（间距 > 20），本体取两列之间；否则整体内缩
    lefts = [x for x in xs if x - x0 < 1]
    rights = [x for x in xs if x1 - x < 1]
    span_x, span_y = x1 - x0, y1 - y0
    if lefts and rights and span_x > 20:
        # 双列器件（DIP）：本体取两列之间
        bx0, bx1 = max(lefts) + PIN_OUT, min(rights) - PIN_OUT
    elif span_x < 1:
        # 单列器件（LED/电阻竖放）：引脚同 x，本体要人为给宽度
        bx0, bx1 = x0 - 10, x0 + 10
    else:
        bx0, bx1 = x0 + PIN_OUT, x1 - PIN_OUT
    if span_y < 1:
        by0, by1 = y0 - 10, y0 + 10
    else:
        by0, by1 = y0 + PIN_OUT, y1 - PIN_OUT
    # 兜底：任何一边退化就退回"以引脚中心为心、各给 10"
    if bx1 - bx0 < 4:
        cx = (x0 + x1) / 2
        bx0, bx1 = cx - 10, cx + 10
    if by1 - by0 < 4:
        cy = (y0 + y1) / 2
        by0, by1 = cy - 10, cy + 10
    return {"minX": bx0, "minY": by0, "maxX": bx1, "maxY": by1}


def _shrink(bb, maxpad):
    """四周内缩，但不许缩到退化（小器件如 SOT-23 bbox 只有 20x30）。

    内缩量取 min(maxpad, 宽/4, 高/4)，保证剩下的是一个非空的本体矩形。
    """
    x0, y0, x1, y1 = (float(bb["minX"]), float(bb["minY"]),
                      float(bb["maxX"]), float(bb["maxY"]))
    w, h = x1 - x0, y1 - y0
    pad = max(2.0, min(float(maxpad), w / 4.0, h / 4.0))
    return {"minX": x0 + pad, "minY": y0 + pad,
            "maxX": x1 - pad, "maxY": y1 - pad}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", default=None, help="不填则处理全部 44 块")
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)

    # 每块板的跨板信号 -> module_port
    cross = {}
    if os.path.isfile(PLAN):
        plan = json.load(open(PLAN, encoding="utf-8"))
        for bd in plan["finalBoards"]:
            cross[bd["name"]] = set(bd.get("crossNets") or [])

    if a.board:
        files = [os.path.join(SRC, a.board + ".json")]
    else:
        files = [p for p in sorted(glob.glob(os.path.join(SRC, "*.json")))
                 if not os.path.basename(p).startswith("_")
                 and os.path.getsize(p) > 0]

    done = 0
    for path in files:
        board = os.path.basename(path)[:-5]
        if not os.path.isfile(path):
            print("!! 缺 %s" % path)
            continue
        try:
            doc = json.load(open(path, encoding="utf-8"))
        except Exception as e:
            print("!! %s 解析失败: %s" % (board, e))
            continue
        mm = doc["modules"][0]
        conn_nets = cross.get(board, set())

        comps = []
        netset = set()
        for pl in mm["placements"]:
            pins = []
            states = {}
            # layout-plan 要求每个引脚声明"朝外方向"（rotation）。IR/composition
            # 里都没有这个字段，按几何推断：从器件 bbox 中心指向引脚的方向就是
            # 引脚的朝外方向。EasyEDA 的 stored rotation 循环为
            # up → right → down → left（每次 +90°），即 right=0, up=90,
            # left=180, down=270。
            _bb = pl["bbox"]
            _cx = (float(_bb["minX"]) + float(_bb["maxX"])) / 2.0
            _cy = (float(_bb["minY"]) + float(_bb["maxY"])) / 2.0
            for p in pl.get("pins") or []:
                net = p.get("net") or ""
                # 引脚朝外方向必须严格按"引脚贴在 bbox 哪条边上"判定，
                # 不能用"离中心最近"——DIP 侧列引脚常常 x 距离远小于 y 距离，
                # 会误判成朝上/朝下（实测把 U7082 的 A15 判成 90°，导致
                # layout-plan 搜索 162 个候选就耗尽）。
                # EasyEDA stored rotation: right=0, up=90, left=180, down=270
                if p.get("x") is None or p.get("y") is None:
                    # 少数板存在坐标缺失的引脚（历史快照不全），跳过该脚的
                    # 方向推断，用 0（layout-plan 会在后面按 bbox 边重新校验）
                    pins.append({"number": p["number"],
                                 "name": p.get("name", p["number"]),
                                 "net": net, "x": p.get("x") or 0,
                                 "y": p.get("y") or 0, "rotation": 0})
                    if net:
                        netset.add(net)
                    else:
                        states[str(p["number"])] = "nc"
                    continue
                if p.get("rotation") is not None:
                    rot = p["rotation"]
                else:
                    pxx, pyy = float(p["x"]), float(p["y"])
                    d_left = abs(pxx - float(_bb["minX"]))
                    d_right = abs(pxx - float(_bb["maxX"]))
                    d_bot = abs(pyy - float(_bb["minY"]))
                    d_top = abs(pyy - float(_bb["maxY"]))
                    best = min((d_left, 180), (d_right, 0), (d_bot, 270), (d_top, 90))
                    rot = best[1]
                # NC_<conn>_<pin> 是未用脚的占位网（gen_v3_netlists 生成），
                # 只连连接器一脚，不是真实信号。必须当作 nc，否则 64 脚排针
                # 会有 64 个"已连接引脚"，标记所需周长 3200 远超符号周长 700，
                # 布局求解在数学上无解。
                if net and net.startswith("NC_"):
                    net = ""
                if net:
                    netset.add(net)
                else:
                    states[str(p["number"])] = "nc"
                rec = {"number": p["number"], "name": p.get("name", p["number"]),
                       "net": net, "x": p["x"], "y": p["y"], "rotation": rot}
                pins.append(rec)
            c = {
                "id": pl["primitiveId"],
                "measurement": {
                    "designator": pl["designator"],
                    "x": pl["x"], "y": pl["y"],
                    "rotation": pl.get("rotation", 0),
                    "mirror": bool(pl.get("mirror", False)),
                    # bbox 必须是「符号本体」，引脚要伸出本体之外。
                    # 我们的 composition 里 bbox 是"引脚外接框"，引脚正好贴在
                    # 边界上，layout-plan 会认为引脚没有朝外的出口，在
                    # U7082 这类 28 脚器件上 2900 候选就耗尽。
                    # 黄金样例 plans/B04-2A_CONV1/layout_plan_input.json 中
                    # LED bbox y[90,115] 而 pin 在 y=120/80，即引脚在外。
                    # 因此把 bbox 四周内缩 PIN_OUT（10）。
                    "bbox": _body_box(pl),
                    "pins": pins,
                },
            }
            if states:
                c["pinStates"] = states
            comps.append(c)

        # core：取引脚最多的 IC（U 开头优先），给它最大布局自由度
        def score(c):
            d = c["measurement"]["designator"]
            n = len(c["measurement"]["pins"])
            return (d.startswith("U"), n)
        core = max(comps, key=score)["id"]

        pol = {}
        for net in netset:
            if net == "GND":
                pol[net] = "local_ground"
            elif net in ("+5V", "+VLED"):
                pol[net] = "local_power"
            else:
                # 全部用 module_port：`direct` 要求真实无交叉线树，在大板上
                # 几乎不可能满足（实测 50000 候选仍卡死在单个器件）。
                # module_port 允许引脚各自带标记，等价于 net-labels 语义但不
                # 受"必须走线到同名标记"的路径约束，是 layout-plan 的可行档位。
                pol[net] = "module_port"

        out = {
            "schemaVersion": 1,
            "coreComponentId": core,
            "components": comps,
            "netPolicies": pol,
            "maxCandidates": 1000000,
        }
        json.dump(out, open(os.path.join(OUT, board + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        done += 1
        print("  %-22s comps=%3d nets=%3d core=%s"
              % (board, len(comps), len(netset),
                 next(c["measurement"]["designator"] for c in comps
                      if c["id"] == core)))

    print("\n共 %d 块板的 layout-plan 输入" % done)


if __name__ == "__main__":
    main()
