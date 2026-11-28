#!/usr/bin/env python3
"""删除旧板前的逐页备份（可精确重建）。

为什么这样写（每条都是实测教训）：
  * `sch list --page <uuid>` 会走 doc switch + pages.list，密集调用必把连接器拖死；
    正确做法是 `doc open <uuid>` 先开页，再用**不带 --page** 的 `sch list`。
  * `project export` 在本工程不可用：
    "Project archive empty or exceeds 16 MiB transport limit" —— 归档超限导不出。
  * 连接器每几十次读写就降级，所以：每页导出后落盘、支持 --resume、
    失败重试 3 次（中间插轻读+停顿），每 15 页强制歇一次。

产物（每页一个目录 <uuid>/）：
  components.json   器件 + 引脚 + 网名 + 坐标 + 器件身份
  netlist.txt       该页 PROTEL 网表
  meta.json         页名/类型/时间戳

用法：
  python -I reconcile/backup_pages2.py --out ../BACKUP_74CNN_20261128/pages
  python -I reconcile/backup_pages2.py --out DIR --limit 5
  python -I reconcile/backup_pages2.py --out DIR --resume
  python -I reconcile/backup_pages2.py --out DIR --pcb        # 也备份 PCB 侧信息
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
PNAME = "74CNN-BRD"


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


def live_window():
    """只认 daemon 报的**当前活跃**窗口。

    坑：window-state.json 与 writeHealth 里会残留大量历史 windowId，
    取错一个就是 "no connector registered for window ..."，
    所以宁可报空也不猜。
    """
    ok, o = sh(["easyeda", "daemon", "health"], timeout=90)
    try:
        d = as_json(o)
        ws = (d.get("found", {}).get("raw", {}) or {}).get("windows") or []
        cand = [w["windowId"] for w in ws if w.get("windowId")]
        if cand:
            return cand[-1]
    except Exception:
        pass
    return None


def breathe(win):
    """连接器降级时的恢复动作：轻读 + 停顿。"""
    sh(["easyeda", "project", "info", "--window", win], timeout=60)
    time.sleep(6)


def open_doc(win, uuid, tries=3):
    for i in range(tries):
        ok, o = sh(["easyeda", "doc", "open", uuid, "--window", win],
                   timeout=240)
        if ok and "opened" in o:
            return True
        breathe(win)
    return False


def list_docs():
    ok, o = sh(["easyeda", "doc", "ls", "--project", PNAME], timeout=300)
    if not ok:
        return []
    rows = []
    for line in o.splitlines():
        m = re.match(r"\s+(schematic|pcb|sch)\s+(\S+)\s+([0-9a-f]{16})\s*$",
                     line)
        if m:
            typ = "pcb" if m.group(1) == "pcb" else "schematic"
            rows.append({"type": typ, "name": m.group(2),
                         "uuid": m.group(3)})
    return rows


def dump_components(win):
    """不带 --page 的 sch list（前提：调用方已 doc open）。"""
    ok, o = sh(["easyeda", "sch", "list", "--include-pins",
                "--include-bbox", "--window", win], timeout=300)
    d = as_json(o)
    if d and d.get("ok"):
        return d
    return None


def dump_netlist(win):
    ok, o = sh(["easyeda", "sch", "netlist", "--type", "protel",
                "--window", win], timeout=300)
    if ok and ("PROTEL" in o.upper() or "DESIGNATOR" in o.upper()):
        return o
    return None


def backup_one(win, page, outdir, want_netlist=True):
    uuid = page["uuid"]
    d = os.path.join(outdir, "pages", uuid)
    os.makedirs(d, exist_ok=True)
    rec = {"uuid": uuid, "name": page["name"], "type": page["type"],
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}

    pc = os.path.join(d, "components.json")
    pn = os.path.join(d, "netlist.txt")
    need_c = not (os.path.isfile(pc) and os.path.getsize(pc) > 100)
    need_n = want_netlist and not (os.path.isfile(pn)
                                   and os.path.getsize(pn) > 100)
    if not need_c and not need_n:
        rec["components"] = "cached"
        rec["netlist"] = "cached" if want_netlist else "skip"
        return rec, False

    if not open_doc(win, uuid):
        rec["open"] = "FAIL"
        rec["components"] = rec["netlist"] = "FAIL"
        return rec, True
    rec["open"] = "ok"

    if need_c:
        got = None
        for _ in range(3):
            got = dump_components(win)
            if got:
                break
            breathe(win)
        if got:
            with open(pc, "w", encoding="utf-8", newline="\n") as f:
                json.dump(got, f, ensure_ascii=False, indent=1)
            rec["components"] = len((got.get("result") or {})
                                    .get("components") or [])
        else:
            rec["components"] = "FAIL"
    else:
        rec["components"] = "cached"

    if need_n:
        nl = None
        for _ in range(3):
            nl = dump_netlist(win)
            if nl:
                break
            breathe(win)
        if nl:
            with open(pn, "w", encoding="utf-8", newline="\n") as f:
                f.write(nl)
            rec["netlist"] = len(nl)
        else:
            rec["netlist"] = "FAIL"
    else:
        rec["netlist"] = "cached" if want_netlist else "skip"

    with open(os.path.join(d, "meta.json"), "w",
              encoding="utf-8", newline="\n") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    bad = rec["components"] == "FAIL" or rec["netlist"] == "FAIL"
    return rec, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--skip-pcb", action="store_true")
    ap.add_argument("--no-netlist", action="store_true")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    win = live_window()
    if not win:
        out("!! 没有可用连接器")
        return 3
    out("window=%s" % win)

    invp = os.path.join(a.out, "doc_inventory.json")
    if a.resume and os.path.isfile(invp):
        inv = json.load(open(invp, encoding="utf-8"))
        out("清单复用 %d 项" % len(inv))
    else:
        inv = list_docs()
        json.dump(inv, open(invp, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("清单 %d 项（schematic %d / pcb %d）"
            % (len(inv), sum(1 for x in inv if x["type"] == "schematic"),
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
                r = json.loads(line)
                if (r.get("components") not in (None, "FAIL")
                        and r.get("netlist") not in (None, "FAIL")):
                    done.add(r["uuid"])
            except Exception:
                pass

    t0 = time.time()
    n_ok = n_fail = 0
    for i, page in enumerate(todo):
        if page["uuid"] in done:
            n_ok += 1
            continue
        rec, bad = backup_one(win, page, a.out,
                              want_netlist=not a.no_netlist)
        with open(logp, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        n_fail += bad
        n_ok += (not bad)
        out("[%3d/%3d] %-22s %s c=%-5s n=%-6s %.0fs"
            % (i + 1, len(todo), page["name"][:22], page["uuid"],
               rec.get("components"), rec.get("netlist"),
               time.time() - t0))
        if (i + 1) % 15 == 0:
            breathe(win)

    out("\n完成 ok=%d fail=%d / %d -> %s"
        % (n_ok, n_fail, len(todo), a.out))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
