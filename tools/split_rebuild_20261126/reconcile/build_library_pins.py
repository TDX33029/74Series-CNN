#!/usr/bin/env python3
"""从已存在的 EDA 页面汇总"完整引脚表"作为库引脚真值。

背景：
  `easyeda lib device get` / `lib symbol get` 都不返回引脚坐标，无法据此
  补齐 composition 里缺的 NC 引脚。但任一已放置该器件的页面，
  `sch list --include-pins` 会给出该器件的全部引脚（含 pinName/坐标/net）。
  于是扫描若干已知页面，把 (deviceUuid -> 完整引脚表) 汇总成离线真值表。

注意：这里按 deviceUuid 汇总。因为同一 deviceUuid 的符号引脚集在库中是
固定的，页面实例只是位姿不同。

用法：
  # 1) 先抓页面（每页一条命令，串行，避免 EDA 压力）
  MSYS_NO_PATHCONV=1 easyeda sch list --page <uuid> --include-pins --include-bbox \
      > v3_page_pins/<uuid>.json
  # 2) 汇总
  python -I -m reconcile.build_library_pins
输出：
  v3_library_pins.json   { deviceUuid: {"name":..., "pins":[{"number","name"}]} }
"""
from __future__ import annotations

import collections
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_page_pins")
OUT = os.path.join(ROOT, "v3_library_pins.json")


def main():
    files = sorted(glob.glob(os.path.join(SRC, "*.json")))
    if not files:
        raise SystemExit("缺 %s/*.json；先把 sch list --include-pins 的页面快照放进去" % SRC)

    # deviceUuid -> {number: name} ；同 deviceUuid 收集最多引脚的那一份
    best = {}
    names = {}
    for p in files:
        if os.path.getsize(p) == 0:
            continue
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        r = d.get("result", d)
        for c in r.get("components") or []:
            dev = c.get("component") or c.get("device") or {}
            du = dev.get("uuid") or ""
            if not du:
                continue
            pins = c.get("pins") or []
            if not pins:
                continue
            cur = {str(x.get("pinNumber")): x.get("pinName") or str(x.get("pinNumber"))
                   for x in pins if x.get("pinNumber") is not None}
            if len(cur) > len(best.get(du, {})):
                best[du] = cur
            nm = dev.get("name") or ""
            if nm and not nm.startswith("={"):
                names.setdefault(du, nm)

    out = {}
    for du, pins in best.items():
        out[du] = {
            "name": names.get(du, ""),
            "pins": [{"number": k, "name": v} for k, v in
                     sorted(pins.items(), key=lambda kv: (len(kv[0]), kv[0]))],
        }

    # 页面快照的 device.uuid 是 16 位 placed-symbol id；composition 用 32 位
    # 库 deviceUuid。两者器件名相同，用名字建等价（同名多义则不登记）。
    ident_path = os.path.join(ROOT, "v3_device_identity.json")
    if os.path.isfile(ident_path):
        ident = json.load(open(ident_path, encoding="utf-8"))
        for key, v in ident.items():
            du32 = v.get("deviceUuid") or ""
            pt = key.split("|")[0]
            if not du32 or du32 in out:
                continue
            matches = [d for d, vv in out.items() if vv.get("name") == pt]
            if len(matches) == 1:
                out[du32] = {"name": pt, "pins": list(out[matches[0]]["pins"])}
            elif len(matches) > 1:
                # 同名多个 16 位条目时，取引脚表最大的（包容性最强）
                matches.sort(key=lambda d: -len(out[d]["pins"]))
                out[du32] = {"name": pt, "pins": list(out[matches[0]]["pins"])}
    json.dump(out, open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("写入 %s" % OUT)
    print("汇总 %d 个 deviceUuid（来自 %d 个页面快照）" % (len(out), len(files)))
    for du, v in sorted(out.items(), key=lambda kv: -len(kv[1]["pins"]))[:12]:
        print("  %s %-22s %2d pins" % (du, v["name"][:22], len(v["pins"])))


if __name__ == "__main__":
    main()
