#!/usr/bin/env python3
"""为 B05~B13 的每块板生成 `pcb_layout3.py` 需要的 LED 模块角色表。

背景：
  B04 的 `.work/auth/ledroles.json` 是手工一次性产物，只有键 `1..9`（B04 九板）。
  `pcb_layout3.py` 靠它把「LED + Q + Rled + Rbase」配对、并把背面驱动件
  锁到与 LED 同 y（用户铁律 C2）。B07~B13 没有这张表，PCB 阶段就卡住。

做法：
  **直接复用原理图阶段已验证的 `render_group.infer_modules()`** ——
  原理图渲染用它推出了标准 LED 模块，且 52 块板的原理图已全部通过引脚级验收，
  所以这套配对结果是被验收过的，不是新发明的启发式。

  输出格式对齐 B04 的 `ledroles.json`：
    { "<板号>": { "<LED ref>": {led,q,rled,rled_rot,rbase,rbase_rot,
                                led_anode_net,qbase_net,qcoll_net,sig_net} } }

  未被识别为标准模块的 LED（ledmod 拒绝的 24 个）不写进表 ——
  它们在 PCB 阶段按「独立的 LED + 独立驱动件」处理，见文档 R6。

用法：
  python -I reconcile/gen_pcb_roles.py --group B07
  python -I reconcile/gen_pcb_roles.py --all
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def dump(p, o):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def _rg():
    spec = importlib.util.spec_from_file_location(
        "rg", os.path.join(HERE, "render_group.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["rg"] = m
    spec.loader.exec_module(m)
    return m


def gen(group):
    rg = _rg()
    build = load(os.path.join(AUTH, "%s_build.json" % group))
    mp = os.path.join(AUTH, "%s_model_renum.json" % group)
    if not os.path.exists(mp):
        mp = os.path.join(AUTH, "%s_model.json" % group)
    model = load(mp)
    pins = rg.model_pins(model)

    out = {}
    stat = []
    for bno in range(1, build["n_boards"] + 1):
        bd = build["boards"][bno - 1]
        mods, rejected = rg.infer_modules(bd, pins)
        per = {}
        for ro in mods:
            per[ro["led"]] = {
                "led": ro["led"], "q": ro["q"],
                "rled": ro["rled"], "rled_rot": ro["rled_rot"],
                "rbase": ro["rbase"], "rbase_rot": ro["rbase_rot"],
                "led_anode_net": ro["led_anode_net"],
                "qbase_net": ro["qbase_net"],
                "qcoll_net": ro["qcoll_net"],
                "sig_net": ro["sig_net"],
            }
        out[str(bno)] = per
        nled = len([x for x in bd["front"] if x["kind"] == "LED"])
        stat.append((bno, nled, len(mods), len(rejected)))
    return out, stat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    todo = ([k for k in sp if k != "B04A_CONV1"] if a.all
            else [k for k in sp if k.upper().startswith(a.group.upper())])
    if not todo:
        log("无匹配组")
        return 2

    bad = 0
    for g in todo:
        roles, stat = gen(g)
        p = os.path.join(AUTH, "%s_ledroles.json" % g)
        dump(p, roles)
        tot_led = sum(s[1] for s in stat)
        tot_mod = sum(s[2] for s in stat)
        tot_rej = sum(s[3] for s in stat)
        log("%-14s %2d 板  LED %3d  标准模块 %3d  未成模块 %2d  -> %s"
            % (g, len(stat), tot_led, tot_mod, tot_rej,
               os.path.basename(p)))
        miss = [s for s in stat if s[1] != s[2] + s[3]]
        if miss:
            bad += 1
            log("   !! 账不平（LED数 != 模块+拒绝）: %s" % miss[:5])
    log("")
    log("%d 组，%d 组异常" % (len(todo), bad))

    # 汇总：全 52 板
    if a.all:
        tl = tm = tr = 0
        for g in todo:
            roles = load(os.path.join(AUTH, "%s_ledroles.json" % g))
            b = load(os.path.join(AUTH, "%s_build.json" % g))
            tl += sum(len([x for x in bd["front"] if x["kind"] == "LED"])
                      for bd in b["boards"])
            tm += sum(len(v) for v in roles.values())
        log("全组汇总: LED %d，标准模块 %d，不成模块 %d（按 R6 独立处理）"
            % (tl, tm, tl - tm))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
