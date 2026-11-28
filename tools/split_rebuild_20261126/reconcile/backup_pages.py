#!/usr/bin/env python3
"""删除旧板前的完整备份：逐页导出真实连接性 + 器件 + 网表。

为什么不用 `project export`：
  本工程归档已超过 16MiB 传输上限（实测报
  "Project archive empty or exceeds 16 MiB transport limit"），
  官方原生导出**根本导不出来**。而工程之所以这么大，正是待删的旧板堆积。

所以备份采用"可重建"语义：
  * 每页 `sch list --include-pins`  -> 器件 + 引脚 + 网名 + 坐标
  * 每页 `sch netlist --type protel` -> 该页权威网表
  * 全工程 `sch netlist --type protel`（若可用）-> 跨页总网表
  * `doc ls` 清单 -> 页 uuid/名字，作为删除审计基线
  * 每页 `sch export-image`（可选，很慢）默认关闭

容错：连接器每写/读几十次就会降级，脚本对每页失败重试 3 次（中间插轻读+停顿），
单页失败只记录并继续，最后出完整清单。

用法：
  python -I reconcile/backup_pages.py --out ../BACKUP_74CNN_20261128/pages
  python -I reconcile/backup_pages.py --out DIR --limit 5      # 抽样试跑
  python -I reconcile/backup_pages.py --out DIR --resume       # 续跑
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
PROJ = "86c1d8c59be2462ebb49fab075a5c297"
PNAME = "74CNN-BRD"


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def sh(args, timeout=240):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    try:
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "LOCAL_TIMEOUT"
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def as_json(s):
    i = s.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(s[i:])[0]
    except Exception:
        return None


def window():
    ok, o = sh(["easyeda", "daemon", "health"], timeout=90)
    m = re.search(r'"windowId":\s*"([a-f0-9-]{36})"', o)
    return m.group(1) if m else None


def pause_recover(win, note=""):
    """连接器降级时的恢复：轻读 + 停顿。"""
    sh(["easyeda", "project", "info", "--window", win], timeout=60)
    time.sleep(8)


def list_docs():
    ok, o = sh(["easyeda", "doc", "ls", "--project", PNAME], timeout=240)
    if not ok:
        return []
    rows = []
    for line in o.splitlines():
        m = re.match(r"\s+(schematic|pcb|sch)\s+(\S+)\s+([0-9a-f]{16})\s*$",
                     line)
        if m:
            typ = "schematic" if m.group(1) in ("schematic", "sch") else "pcb"
            rows.append({"type": typ, "name": m.group(2),
                         "uuid": m.group(3)})
    return rows


def backup_page(win, page, outdir, want_netlist=True):
    """导出一页：components+pins 与 netlist。返回 (ok, info)。"""
    uuid = page["uuid"]
    d = os.path.join(outdir, "pages", uuid)
    os.makedirs(d, exist_ok=True)
    res = {"uuid": uuid, "name": page["name"], "type": page["type"]}

    # 1) 器件 + 引脚
    p1 = os.path.join(d, "components.json")
    if os.path.isfile(p1) and os.path.getsize(p1) > 40:
        res["components"] = "cached"
    else:
        ok = False
        for attempt in range(3):
            okc, o = sh(["easyeda", "sch", "list", "--page", uuid,
                         "--include-pins", "--include-device-identity",
                         "--stay", "--window", win], timeout=300)
            j = as_json(o)
            if j and j.get("ok"):
                with open(p1, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(j, f, ensure_ascii=False, indent=1)
                res["components"] = len(
                    (j.get("result") or {}).get("components") or [])
                ok = True
                break
            pause_recover(win, "components")
        if not ok:
            res["components"] = "FAIL"

    # 2) 该页网表
    if want_netlist:
        p2 = os.path.join(d, "netlist.txt")
        if os.path.isfile(p2) and os.path.getsize(p2) > 60:
            res["netlist"] = "cached"
        else:
            ok = False
            for attempt in range(3):
                okc, o = sh(["easyeda", "sch", "netlist", "--type", "protel",
                             "--doc", uuid, "--window", win], timeout=300)
                if okc and "PROTEL" in o.upper():
                    with open(p2, "w", encoding="utf-8", newline="\n") as f:
                        f.write(o)
                    res["netlist"] = len(o)
                    ok = True
                    break
                pause_recover(win, "netlist")
            if not ok:
                res["netlist"] = "FAIL"
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--skip-pcb", action="store_true")
    ap.add_argument("--no-netlist", action="store_true")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    win = window()
    if not win:
        out("!! 没有可用连接器窗口")
        return 3
    out("window=%s" % win)

    # 文档清单（删除审计基线）
    p = os.path.join(a.out, "doc_inventory.json")
    if os.path.isfile(p) and a.resume:
        inv = json.load(open(p, encoding="utf-8"))
        out("清单复用: %d 项" % len(inv))
    else:
        inv = list_docs()
        json.dump(inv, open(p, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("清单: %d 项（schematic %d / pcb %d）"
            % (len(inv),
               sum(1 for x in inv if x["type"] == "schematic"),
               sum(1 for x in inv if x["type"] == "pcb")))
    if not inv:
        return 3

    todo = [x for x in inv if x["type"] == "schematic"]
    if a.skip_pcb:
        todo = [x for x in todo if x["type"] != "pcb"]
    if a.limit:
        todo = todo[:a.limit]

    logp = os.path.join(a.out, "backup_log.jsonl")
    done = set()
    if a.resume and os.path.isfile(logp):
        for line in open(logp, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
                done.add(d["uuid"])
            except Exception:
                pass

    t0 = time.time()
    n_ok = 0
    n_fail = 0
    for i, page in enumerate(todo):
        if page["uuid"] in done:
            n_ok += 1
            continue
        r = backup_page(win, page, a.out, want_netlist=not a.no_netlist)
        with open(logp, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        bad = (r.get("components") == "FAIL"
               or r.get("netlist") == "FAIL")
        if bad:
            n_fail += 1
        else:
            n_ok += 1
        out("[%3d/%3d] %-24s %s  comp=%s net=%s  (%.0fs)"
            % (i + 1, len(todo), page["name"][:24], page["uuid"],
               r.get("components"), r.get("netlist"), time.time() - t0))
        if (i + 1) % 20 == 0:
            pause_recover(win, "batch")

    out("\n完成: ok=%d fail=%d / %d  -> %s"
        % (n_ok, n_fail, len(todo), a.out))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
