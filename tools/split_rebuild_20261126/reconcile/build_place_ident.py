#!/usr/bin/env python3
"""建 place_ident 库映射 —— "器件名|封装" -> 库器件 uuid。

为什么需要：渲染器 `render_final.py` 放器件时用
    eda.sch_PrimitiveComponent.create({libraryUuid, uuid}, x, y, ...)
其中 uuid 是**库器件 uuid**（不是工程内实例 id，也不是封装 uuid）。
B04 的 `.work/auth/place_ident.json` 是手工一次性产物（24 条），没有生成器，
这是泛化到 52 块板的最后一块拼图。

工作方式：
  1. 种子缓存：把 B04 已验证的 24 条 + 手工补的 4 条硬编码进来，直接命中
  2. 对其余组合，按封装名查 `easyeda lib search`，取 footprintName 完全等于
     目标封装的第一条
  3. 结果写 `<组>_place_ident.json`，同时更新全局缓存 `.work/auth/place_ident_cache.json`
  4. 查不到的**逐条报出**（不许静默跳过）

注意：必须独占 EDA（lib search 走连接器）。

用法：
  python -I reconcile/build_place_ident.py --all --window <id>
  python -I reconcile/build_place_ident.py --all --window <id> --offline
    --offline 只用缓存，不查 EDA（用于检查还缺什么）
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
CACHE = os.path.join(AUTH, "place_ident_cache.json")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
LIB = "0819f05c4eef4c71ace90d822a990e87"

# B04 已验证的种子（全部实测通过，655 器件渲染成功）
SEED = {
    "SN74HC157N|DIP-16_L20.4-W5.8-P2.54-LS7.6-BL": "a80aadb004be4f278364aeb18113dd94",
    "CD74HC283E|DIP-16_L19.8-W6.5-P2.54-LS7.6-BL": "4cdc32bf09174d6a8952e3dd3ad3794e",
    "SN74HCT273N|PDIP-20_L25.4-W6.4-P2.54-LS7.6-BL": "a7fdb73aa829423b9f3a860a4c112caf",
    "CD74HCT574EE4|PDIP-20_L25.9-W6.6-P2.54-LS7.9-BL": "69b7b9f6fdb24dfa9b0381d0687934b6",
    "CD74HC245E|PDIP-20_L25.9-W6.6-P2.54-LS7.9-BL": "ac4e743e6bb34287a201f1be6a6d3aa2",
    "HLMP-S301|LED-TH_L5.0-W2.0-RD": "63d066375075417d84316cf0ed4f9148",
    "S8050|SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR": "19cbdd966f174763acafb09641d60f4c",
    "Res_0402|R0402": "91a2612de3e3479bbbf64adbcfa73f93",
    "X6522WV-2x32H-C60D30-E80|HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2": "3e4ee5c25edc40398db21a166f54374a",
}
# B04 place_ident.json 里的其它条目会在加载时并入（见 load_cache）


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def load_cache():
    c = dict(SEED)
    # 并入 B04 已验证的 place_ident.json
    p = os.path.join(AUTH, "place_ident.json")
    if os.path.exists(p):
        for k, v in json.load(open(p, encoding="utf-8")).items():
            if v.get("uuid"):
                c[k] = v["uuid"]
    if os.path.exists(CACHE):
        c.update(json.load(open(CACHE, encoding="utf-8")))
    return c


def save_cache(c):
    json.dump(c, open(CACHE, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1, sort_keys=True)


def cli(args, timeout=120):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def search_fp(fp, window):
    """按封装名搜库器件，返回 uuid 或 None。"""
    rc, out = cli(["lib", "search", "--query", fp, "--limit", "10",
                   "--window", window])
    if rc != 0:
        return None, out[-160:]
    i = out.find("{")
    if i < 0:
        return None, "no json"
    try:
        d = json.JSONDecoder().raw_decode(out[i:])[0]
    except Exception:
        return None, "json err"
    for c in (d.get("result") or {}).get("components", []):
        if c.get("footprintName") == fp and c.get("uuid"):
            return c["uuid"], c.get("name")
    return None, "no exact footprint match"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--window", default="")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()

    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    todo = ([k for k in sp if k != "B04A_CONV1"] if a.all
            else [k for k in sp if k.upper().startswith(a.group.upper())])

    cache = load_cache()
    log("缓存种子 %d 条" % len(cache))

    # 收集所有需要的 (cname|fp)
    need = {}
    for gname in todo:
        bp = os.path.join(AUTH, "%s_build.json" % gname)
        if not os.path.exists(bp):
            log("%-14s !! 缺 build" % gname)
            continue
        b = json.load(open(bp, encoding="utf-8"))
        s = set()
        for bd in b["boards"]:
            for x in bd["front"] + bd["back"]:
                # build 里没有 cname（模型里没有器件型号），用 fp 作键
                # 渲染时也会退化到 fp；这是已知限制，见文档缺口 2
                s.add(x["fp"])
        need[gname] = s
        log("%-14s 需 %d 种封装" % (gname, len(s)))

    allfp = sorted({fp for s in need.values() for fp in s})
    log("")
    log("合计 %d 种不同封装" % len(allfp))

    missing = []
    resolved = 0
    for fp in allfp:
        hit = next((k for k in cache if k.endswith("|" + fp)), None)
        if hit:
            resolved += 1
            continue
        if a.offline or not a.window:
            missing.append((fp, "offline"))
            continue
        uu, note = search_fp(fp, a.window)
        if uu:
            cache["?" + "|" + fp] = uu
            save_cache(cache)
            resolved += 1
            log("  + %-48s -> %s (%s)" % (fp, uu, note))
        else:
            missing.append((fp, note))
            log("  ! %-48s 查不到: %s" % (fp, note))

    log("")
    log("已解析 %d / %d 种" % (resolved, len(allfp)))
    if missing:
        log("缺 %d 种:" % len(missing))
        for fp, why in missing:
            log("   %-48s %s" % (fp, why))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
