#!/usr/bin/env python3
"""校验一页的连接是不是**电气正确**，而不是"网名文字相同"。

为什么不能比网名：
  权威网表里的本地网叫 `N_2N2356`，而宿主保存后把同样的网写回成 `$2N2356`。
  逐字比较会把 100% 正确的页判成 MISS。真正的判据是
  **每条网上的引脚集合一致** —— 网名只是标签。

判据（全部满足才算过）：
  1. 计划里每条网的引脚集合 == 实际里对应网的引脚集合（按集合配对，不看名字）
  2. 每个引脚实际挂的网，其成员集合与计划一致
  3. 器件位号齐全
  4. 无 bridge（共线短路）—— 由 sch bridge-check 保证，本脚本不重复

用法：
  python -I reconcile/verify_page_partition.py --board B08-5_FC1-2 --page-index 1
  python -I reconcile/verify_page_partition.py --board X --page-index 0 --json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
LAYOUT = os.path.join(ROOT, "v3_layout_final")


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def sh(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    try:
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    return (r.stdout or "") + (r.stderr or "")


def read_live(window):
    s = sh(["easyeda", "sch", "list", "--include-pins", "--window", window])
    if not s:
        return None
    i = s.find("{")
    if i < 0:
        return None
    try:
        d = json.JSONDecoder().raw_decode(s[i:])[0]
    except Exception:
        return None
    if not d.get("ok"):
        return None
    comps = [c for c in (d.get("result") or {}).get("components") or []
             if c.get("componentType") == "part"]
    # pin -> net
    pin2net = {}
    for c in comps:
        for p in c.get("pins") or []:
            if p.get("net"):
                pin2net["%s:%s" % (c.get("designator"), p.get("pinNumber"))] = p["net"]
    return comps, pin2net


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--page-index", type=int, default=0)
    ap.add_argument("--window", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    lay = json.load(open(os.path.join(LAYOUT, a.board + ".json"),
                         encoding="utf-8"))
    pg = lay["pages"][a.page_index]
    r = read_live(a.window)
    if not r:
        out("!! 读回失败")
        return 4
    comps, pin2net = r

    # ---- 计划侧 ----
    plan_net_pins = {}
    for pl in pg["placements"]:
        for p in pl["pins"]:
            net = p.get("net") or ""
            if not net or net.startswith("NC_"):
                continue
            plan_net_pins.setdefault(net, set()).add(
                "%s:%s" % (pl["designator"], p["number"]))
    # ---- 实际侧 ----
    live_net_pins = {}
    for pin, net in pin2net.items():
        live_net_pins.setdefault(net, set()).add(pin)

    plan_sets = {frozenset(v) for v in plan_net_pins.values() if len(v) > 1}
    live_sets = {frozenset(v) for v in live_net_pins.values() if len(v) > 1}

    # 单脚网：计划里通常不该有（除连接器 NC/未用脚），只报告不判欠
    plan_single = {k: v for k, v in plan_net_pins.items() if len(v) == 1}

    matched = plan_sets & live_sets
    missing = plan_sets - live_sets
    extra = live_sets - plan_sets

    devs_plan = [pl["designator"] for pl in pg["placements"]]
    devs_have = {c.get("designator") for c in comps}
    devs_ok = [d for d in devs_plan if d in devs_have]
    devs_miss = [d for d in devs_plan if d not in devs_have]

    ok = not missing and not devs_miss
    res = {
        "board": a.board, "page": a.page_index,
        "nets_plan": len(plan_sets), "nets_matched": len(matched),
        "nets_missing": len(missing), "nets_extra": len(extra),
        "devs_plan": len(devs_plan), "devs_ok": len(devs_ok),
        "devs_missing": devs_miss,
        "plan_single_pin_nets": {k: sorted(v) for k, v in plan_single.items()},
        "ok": ok,
    }
    if a.json:
        out(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        out("%s p%d: 网 %d/%d 成员一致 | 器件 %d/%d"
            % (a.board, a.page_index, len(matched), len(plan_sets),
               len(devs_ok), len(devs_plan)))
        if devs_miss:
            out("  缺器件: %s" % ", ".join(devs_miss))
        if missing:
            out("  未对上的网 %d 条：" % len(missing))
            for s in list(missing)[:8]:
                out("    " + ", ".join(sorted(s))[:160])
        if extra:
            out("  多出的网 %d 条（计划里没有）：" % len(extra))
            for s in list(extra)[:5]:
                out("    " + ", ".join(sorted(s))[:160])
        if plan_single:
            out("  计划里的单脚网 %d 条（可能漏连）：" % len(plan_single))
            for k, v in list(plan_single.items())[:8]:
                out("    %s -> %s" % (k, ", ".join(sorted(v))))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
