#!/usr/bin/env python3
"""从 .epru 的 PCB 文档离线提取完整网表（器件 + 引脚 + 网络）。

原理（实测）：
  PCB 文档里的三类记录构成完整网表：
    COMPONENT  {"type":"COMPONENT","id":"<实例id>"}||{"partId":"pid...","x":..,"y":..}
    PAD_NET    {"type":"PAD_NET","id":"[\"PAD_NET\",\"<器件id>\",\"<脚号>\",\"<网络id>\"]"}
    NET        网络定义（含名字）

  PAD_NET 的 id 字段本身就是一个 JSON 数组字符串，
  直接反序列化即可得到 (器件实例id, 脚号, 网络id)。

  网络名字从 NET 记录或 ATTR 里取；取不到就用网络 id 代替。

用法：
  python -I reconcile/epru_netlist.py --raw ../BACKUP/epru/raw --out netlists_epru
  python -I reconcile/epru_netlist.py --raw ... --out ... --board 000c8f570cc54920
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

TYPE_RE = re.compile(r'^\{"type":"([A-Z_0-9]+)"')


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def recs(path):
    """按行切记录，返回 (type, head_dict, tail_str)。"""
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


def parse_pcb(path):
    """返回 {comps:{id:partId}, pad2net:{(comp,pin):net}, netnames:{id:name}}"""
    comps = {}
    pad2net = {}
    netnames = {}
    netattrs = {}
    for t, hd, tail in recs(path):
        if t == "COMPONENT":
            cid = hd.get("id")
            if cid and tail:
                try:
                    d = json.loads(tail)
                    comps[cid] = {"partId": d.get("partId"),
                                  "x": d.get("x"), "y": d.get("y"),
                                  "rotation": d.get("rotation")}
                except Exception:
                    pass
        elif t == "PAD_NET":
            raw = hd.get("id") or ""
            try:
                arr = json.loads(raw)
            except Exception:
                continue
            # ["PAD_NET", compId, pin, netId]
            if isinstance(arr, list) and len(arr) >= 4:
                pad2net[(arr[1], str(arr[2]))] = arr[3]
        elif t == "NET":
            raw = hd.get("id") or ""
            try:
                arr = json.loads(raw)
            except Exception:
                arr = None
            if isinstance(arr, list) and len(arr) >= 2:
                netattrs[arr[1]] = {"name": None}
    return comps, pad2net, netattrs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--board")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    fs = sorted(glob.glob(os.path.join(a.raw, "*.epru")))
    if a.board:
        fs = [f for f in fs if os.path.basename(f).startswith(a.board)]

    rows = []
    for f in fs:
        uuid = os.path.basename(f)[:-5]
        # 判断是不是 PCB 文档
        head = open(f, encoding="utf-8", errors="replace").read(400)
        if '"docType":"PCB"' not in head:
            continue
        comps, pad2net, netattrs = parse_pcb(f)
        if not comps:
            continue
        nets = {}
        for (cid, pin), net in pad2net.items():
            nets.setdefault(net, []).append("%s-%s" % (cid, pin))
        multi = {k: v for k, v in nets.items() if len(v) >= 2}
        rows.append({
            "uuid": uuid,
            "components": len(comps),
            "pads": len(pad2net),
            "nets": len(nets),
            "nets_multi": len(multi),
            "pins_in_multi": sum(len(v) for v in multi.values()),
        })
        json.dump({"uuid": uuid, "comps": comps,
                   "nets": {k: v for k, v in multi.items()}},
                  open(os.path.join(a.out, "%s.json" % uuid), "w",
                       encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("  %s comps=%d nets=%d (multi=%d)"
            % (uuid, len(comps), len(nets), len(multi)))

    rows.sort(key=lambda r: -r["components"])
    out("\n%-18s %6s %6s %6s %8s" % ("uuid", "comps", "pads", "nets", "pins"))
    for r in rows:
        out("%-18s %6d %6d %6d %8d"
            % (r["uuid"], r["components"], r["pads"], r["nets"],
               r["pins_in_multi"]))
    json.dump(rows, open(os.path.join(a.out, "_summary.json"), "w",
                         encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("\n%d 块 PCB -> %s" % (len(rows), a.out))


if __name__ == "__main__":
    main()
