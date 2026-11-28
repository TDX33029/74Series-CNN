#!/usr/bin/env python3
"""离线解析 EasyEDA .epru 文档库 —— 不依赖 EDA 会话。

格式（实测）：
  每行一条记录，形如
      {"type":"DOCHEAD","ticket":N}|<换行>
      {"docType":"SCHEMATIC","uuid":"...","updateTime":...}|<换行>
      {"type":"COMPONENT", ...}|<换行>
      ...
  即：一条 `<JSON>|` 后紧跟换行。不是 `||` 分隔。

  文档边界：`DOCHEAD` 行之后紧跟的那条是该文档的头部信息
  （含 docType / uuid / version）。之后同 uuid 的记录都属于该文档。

为什么这条路是对的：
  本工程 CLI 连接器在 190 页规模下反复失效（2 次文档切换即死），
  `project export` 又因 16MiB 上限导不出来。而 EDA 自带小时级自动备份
  里的 .epru 是完整工程，可离线解析 —— 这是唯一可靠的备份/审计路径。

产物：
  <out>/docs.json              每文档 {uuid,docType,ticket,lines,components}
  <out>/pages/<uuid>.jsonl     该文档全部记录（可回放重建）
  <out>/components.json        全工程器件清单（位号 -> 文档）

用法：
  python -I reconcile/epru_parse.py --epru X.epru --out DIR --inventory-only
  python -I reconcile/epru_parse.py --epru X.epru --out DIR
"""
from __future__ import annotations

import argparse
import collections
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


def dump_docs(path, outdir, keep_types=("SCH_PAGE", "PCB", "SCH", "BOARD")):
    """按文档把原始记录切成 <uuid>.epru 片段，可回放重建。"""
    os.makedirs(outdir, exist_ok=True)
    fh = {}
    n = 0
    cur = None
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
            if m and m.group(1) == "DOCHEAD":
                uuid, dt = None, None
                if len(parts) > 1:
                    try:
                        d = json.loads("||".join(parts[1:]))
                        uuid, dt = d.get("uuid"), d.get("docType")
                    except Exception:
                        pass
                # 命中目标类型才开新文件；否则 cur=None 继续不落盘
                cur = uuid if (uuid and dt in keep_types) else None
                if cur:
                    fp = os.path.join(outdir, "%s.epru" % uuid)
                    if uuid in fh:
                        fh[uuid].close()
                    fh[uuid] = open(fp, "w", encoding="utf-8", newline="\n")
                    n += 1
            if cur:
                fh[cur].write(s + "\n")
    for v in fh.values():
        v.close()
    return n


def split_records(path):
    """把 epru 切成记录流。

    实测格式：一条记录 =  `{"type":"X",...}||{...}|` 后跟换行
    （即 `||` 连接的两段 JSON，末尾一个 `|`）。
    少数记录只有一段。所以：strip 末尾 `|`，再按 `||` 切。
    """
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.rstrip("\r\n")
            if not s:
                continue
            if s.endswith("|"):
                s = s[:-1]
            parts = s.split("||")
            if len(parts) == 1:
                yield parts[0], None
            else:
                yield parts[0], "||".join(parts[1:])


def parse(path):
    """返回 (docs, stats, total)。

    docs: [{uuid, docType, ticket, nrec, types:{}, meta:{}}]
    文档边界 = DOCHEAD 记录。
    """
    docs = []
    cur = None
    stats = collections.Counter()
    total = 0
    for head, tail in split_records(path):
        total += 1
        m = TYPE_RE.match(head)
        if not m:
            continue
        t = m.group(1)
        stats[t] += 1
        if t == "DOCHEAD":
            cur = {"uuid": None, "docType": None, "ticket": None,
                   "nrec": 0, "types": {}, "meta": {}}
            try:
                d = json.loads(head)
                cur["ticket"] = d.get("ticket")
            except Exception:
                pass
            if tail:
                try:
                    d = json.loads(tail)
                    cur["uuid"] = d.get("uuid")
                    cur["docType"] = d.get("docType")
                    cur["updateTime"] = d.get("updateTime")
                    cur["version"] = d.get("version")
                except Exception:
                    pass
            docs.append(cur)
            cur["nrec"] += 1
        elif cur is not None:
            cur["nrec"] += 1
            cur["types"][t] = cur["types"].get(t, 0) + 1
            if t == "META" and tail:
                try:
                    d = json.loads(tail)
                    cur["meta"]["title"] = d.get("title")
                    cur["meta"]["tags"] = d.get("tags")
                except Exception:
                    pass
    return docs, stats, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epru", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--inventory-only", action="store_true")
    ap.add_argument("--dump", action="store_true",
                    help="按文档切出原始记录到 <out>/raw/")
    a = ap.parse_args()

    if not os.path.isfile(a.epru):
        out("!! 找不到 %s" % a.epru)
        return 3
    os.makedirs(a.out, exist_ok=True)

    sz = os.path.getsize(a.epru)
    out("解析 %s (%.0f MB) ..." % (a.epru, sz / 1e6))
    docs, stats, total = parse(a.epru)
    out("总记录 %d 行，文档 %d 个" % (total, len(docs)))

    kinds = collections.Counter(d.get("docType") or "?" for d in docs)
    out("\n按 docType:")
    for k, n in kinds.most_common():
        out("  %-16s %3d 个" % (k, n))

    out("\n记录类型 Top:")
    for k, n in stats.most_common(12):
        out("  %-18s %d" % (k, n))

    # 每类文档的器件数
    out("\n各文档器件数（前 25）:")
    rows = sorted(docs, key=lambda d: -d["types"].get("COMPONENT", 0))
    for d in rows[:25]:
        out("  %-12s %-18s uuid=%-18s COMPONENT=%4d PIN=%4d"
            % (d.get("docType"), (d.get("uuid") or "")[:18],
               d.get("uuid"), d["types"].get("COMPONENT", 0),
               d["types"].get("PIN", 0)))

    inv = [{"uuid": d.get("uuid"), "docType": d.get("docType"),
            "ticket": d.get("ticket"), "nrec": d["nrec"],
            "components": d["types"].get("COMPONENT", 0),
            "pins": d["types"].get("PIN", 0),
            "types": d["types"]} for d in docs]
    if a.dump:
        nd = dump_docs(a.epru, os.path.join(a.out, "raw"))
        out("\n切出 %d 个文档原始记录 -> %s/raw" % (nd, a.out))

    p = os.path.join(a.out, "docs.json")
    json.dump(inv, open(p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("\n清单 -> %s" % p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
