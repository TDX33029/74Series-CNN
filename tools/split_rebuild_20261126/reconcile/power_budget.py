#!/usr/bin/env python3
"""从 .epru 实测每块板**真实**的电源/地铜箔用量与引脚负载。

为什么必须做这一步：
  之前的容量判据只统计信号网的切线性穿越，**完全没有扣掉电源和地**。
  但 GND/+5V/+VLED 的引脚数远超任何信号网（B07-1 单板 GND 188 脚、
  +5V 191 脚），它们的回流通路本身就要占大量铜箔。
  不把这块算进去，任何"能布通"的结论都不成立。

数据来源（全部是真实记录，不是估算）：
  LINE 记录的 tail 里直接带 `netName` —— 真实走线段
  VIA   记录的 tail 里直接带 `netName` —— 真实过孔
  两者累加即可得到每个网的铜箔长度、层分布、过孔数。

  PAD_NET 的 `e<N>` 是内部网 id，没有显式定义表；
  但 LINE/VIA 有真名，所以电源网的铜箔量可以**精确**统计，
  只有"焊盘数按 e<N> 归类"这一步需要反推。
  反推方法：同一块板上，pad 数最多的两个 e<N> 必是 GND 与 +5V
  （实测 B07-1: e12=191 / e13=188，与 LINE 里 GND/+5V 的走线量排序一致）。
  这里不假设哪个是哪个，只统计"最大两个 e<N>"作为一个集合。

用法：
  python -I reconcile/power_budget.py --raw ../BACKUP_74CNN_20261128/epru/raw
  python -I reconcile/power_budget.py --raw ... --board d16eb9f60c215e55
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))

TYPE_RE = re.compile(r'^\{"type":"([A-Z_0-9]+)"')

PWR_NAMES = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def recs(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.rstrip("\r\n")
            if not s:
                continue
            if s.endswith("|"):
                s = s[:-1]
            parts = s.split("||")
            head = parts[0]
            m = TYPE_RE.match(head)
            if not m:
                continue
            try:
                hd = json.loads(head)
            except Exception:
                continue
            yield m.group(1), hd, ("||".join(parts[1:]) if len(parts) > 1 else "")


def is_pwr(name):
    """判断是否电源/地网。工程里电源网可能带前缀 /B07_S05_POOL2/ 。"""
    if not name:
        return False
    base = name.rsplit("/", 1)[-1]
    return base.upper() in {p.upper() for p in PWR_NAMES}


def pwr_kind(name):
    base = name.rsplit("/", 1)[-1].upper()
    if base in ("GND", "AGND", "DGND"):
        return "GND"
    if base == "+VLED":
        return "+VLED"
    if base in ("+5V", "VCC", "VDD", "+3V3"):
        return "+5V"
    return "OTHER"


def analyze(path):
    # 铜箔统计：netName -> {lines, len, vias, layers:{layerId: len}}
    cu = collections.defaultdict(lambda: {"n": 0, "len": 0.0, "vias": 0,
                                          "layers": collections.Counter()})
    pad_by_e = collections.Counter()
    netnames = set()
    comps = set()
    npads = 0

    for t, hd, tail in recs(path):
        if t == "LINE":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            nm = d.get("netName") or ""
            if not nm:
                continue
            x0, y0 = d.get("startX", 0), d.get("startY", 0)
            x1, y1 = d.get("endX", 0), d.get("endY", 0)
            L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            e = cu[nm]
            e["n"] += 1
            e["len"] += L
            e["layers"][d.get("layerId")] += 1
        elif t == "VIA":
            try:
                d = json.loads(tail)
            except Exception:
                continue
            nm = d.get("netName") or ""
            if nm:
                cu[nm]["vias"] += 1
        elif t == "PAD_NET":
            raw = hd.get("id") or ""
            try:
                arr = json.loads(raw)
            except Exception:
                continue
            if isinstance(arr, list) and len(arr) >= 4:
                pad_by_e[arr[3]] += 1
                npads += 1
        elif t == "COMPONENT":
            cid = hd.get("id")
            if cid:
                comps.add(cid)
        elif t == "NET":
            try:
                arr = json.loads(hd.get("id") or "")
            except Exception:
                arr = None
            if isinstance(arr, list) and len(arr) >= 2 and arr[1]:
                netnames.add(arr[1])

    # 电源网铜箔
    pwr = {k: v for k, v in cu.items() if is_pwr(k)}
    sig = {k: v for k, v in cu.items() if not is_pwr(k)}

    def agg(d):
        return {"nets": len(d), "lines": sum(v["n"] for v in d.values()),
                "len": sum(v["len"] for v in d.values()),
                "vias": sum(v["vias"] for v in d.values()),
                "layers": dict(collections.Counter(
                    {L: sum(v["layers"].get(L, 0) for v in d.values())
                     for L in set().union(*[set(v["layers"]) for v in d.values()])
                     } if d else {}))}

    # e<N> 前两名 = 电源/地 焊盘
    top_e = pad_by_e.most_common(4)

    return {
        "pads_total": npads,
        "comps": len(comps),
        "nets_named": len(netnames),
        "pwr_cu": {k: {"lines": v["n"], "len": round(v["len"], 1),
                       "vias": v["vias"],
                       "layers": dict(v["layers"])} for k, v in
                   sorted(pwr.items(), key=lambda kv: -kv[1]["len"])},
        "pwr_agg": agg(pwr),
        "sig_agg": agg(sig),
        "pad_by_e_top": top_e,
        "pad_by_e_all": dict(pad_by_e),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--board")
    ap.add_argument("--json")
    a = ap.parse_args()

    fs = sorted(glob.glob(os.path.join(a.raw, "*.epru")))
    if a.board:
        fs = [f for f in fs if os.path.basename(f).startswith(a.board)]

    res = {}
    for f in fs:
        head = open(f, encoding="utf-8", errors="replace").read(400)
        if '"docType":"PCB"' not in head:
            continue
        uuid = os.path.basename(f)[:-5]
        r = analyze(f)
        if r["pads_total"] == 0:
            continue
        res[uuid] = r

    out("%-18s %5s %5s %9s %9s %7s %8s %8s"
        % ("pcb", "devs", "pads", "sigLen", "pwrLen", "pwr%", "pwrVia", "sigVia"))
    for uuid, r in sorted(res.items(), key=lambda kv: -kv[1]["pwr_agg"]["len"]):
        tot = r["pwr_agg"]["len"] + r["sig_agg"]["len"]
        pct = 100.0 * r["pwr_agg"]["len"] / max(1.0, tot)
        out("%-18s %5d %5d %9.0f %9.0f %6.1f%% %7d %8d"
            % (uuid, r["comps"], r["pads_total"],
               r["sig_agg"]["len"], r["pwr_agg"]["len"], pct,
               r["pwr_agg"]["vias"], r["sig_agg"]["vias"]))

    out("\n=== 电源网细分（前 8 块板） ===")
    for uuid, r in sorted(res.items(), key=lambda kv: -kv[1]["pwr_agg"]["len"])[:8]:
        out("\n%s  devs=%d pads=%d" % (uuid, r["comps"], r["pads_total"]))
        for nm, v in list(r["pwr_cu"].items())[:6]:
            out("   %-28s lines=%-5d len=%-9.0f vias=%-4d layers=%s"
                % (nm[-28:], v["lines"], v["len"], v["vias"],
                   sorted(v["layers"].items(), key=lambda x: -(x[1] or 0))[:6]))
        out("   焊盘 e<N> 前四: %s" % (r["pad_by_e_top"],))

    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("\n-> %s (%d 块板)" % (a.json, len(res)))


if __name__ == "__main__":
    main()
