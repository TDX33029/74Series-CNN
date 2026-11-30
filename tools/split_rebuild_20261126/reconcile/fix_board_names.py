#!/usr/bin/env python3
"""按 pcbUuid 纠正 B05~B13 的 Board 名 / PCB 名，逐板一次官方桥请求。

背景：`dmt_Board.modifyBoardName` 只作用于“当前打开的工程”，若工程没切成功，
按板名匹配会改到别的工程的板（历史已出现 B06 的板被改成 B10A-2_ARGMAX）。
本脚本每次先用 `project info` 验证当前工程 uuid，再按 pcbUuid 找到实际 Board 名，
绝不按板名猜；Board 名和 PCB 名分成两个独立请求，避免长请求超 90s。
"""
from __future__ import annotations
import json, os, re, subprocess, sys, time
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
TOOLS = os.path.dirname(ROOT)
BRIDGE = os.path.join(TOOLS, "bridge_run.py")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")


def jparse(out):
    i = out.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(out[i:])[0]
    except Exception:
        return None


def cur_window():
    d = jparse(cli(["health"], 120)) or {}
    for w in (((d.get("found") or {}).get("raw") or {}).get("windows") or []):
        if w.get("windowId"):
            return w["windowId"]
    return None


def run_js(code):
    tmp = os.path.join(ROOT, ".work", "fix_name_one.js")
    open(tmp, "w", encoding="utf-8").write(code)
    r = subprocess.run([sys.executable, "-I", BRIDGE, tmp],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=TOOLS)
    s = (r.stdout or "").strip()
    if r.returncode != 0:
        return None, s[-500:]
    i = s.find("{")
    if i < 0:
        return None, s[-500:]
    try:
        return json.loads(s[i:]), None
    except Exception as e:
        return None, "bad json: %s %s" % (e, s[-300:])


def bridge_call(code, desc):
    for attempt in (1, 2):
        res, err = run_js(code)
        if not err:
            return res, None
        print("    retry %s: %s" % (desc, err[-160:]), flush=True)
        time.sleep(5)
    return None, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default=None)
    a = ap.parse_args()
    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    keys = [k for k in sp if re.match(r"B(0[5-9]|1[0-3])A_", k)]
    if a.group:
        keys = [k for k in keys if k.upper().startswith(a.group.upper())]
    w = cur_window()
    fails = []
    for k in keys:
        rec = sp[k]; proj = rec.get("uuid")
        print("== %s (%s)" % (k, proj), flush=True)
        cli(["project", "open", "--window", w, "--project-uuid", proj,
             "--allow-discard-unsaved", "--skip-version-check"], 600)
        info = jparse(cli(["project", "info"], 120)) or {}
        cur = ((info.get("context") or {}).get("projectUuid"))
        if cur != proj:
            print("  !! 当前工程不是目标：%s，停手" % cur, flush=True)
            fails.append({"group": k, "error": "project mismatch %s" % cur})
            continue
        exp = {v["p"]: n for n, v in rec.get("boards", {}).items() if v.get("p")}
        # 必须先打开该工程的一张 PCB：没有活动文档时宿主对 Board 改名返回 false，
        # 且 mutationContextAvailable=false。B05 能改成功就是因为当时有活动页。
        first_pcb = sorted(exp.keys())[0]
        opened = cli(["doc", "open", first_pcb, "--project", proj], 180)
        if "opened" not in opened.lower() and "✓" not in opened:
            print("  !! 无法打开活动文档：%s" % opened[-300:], flush=True)
            fails.append({"group": k, "error": "no active document"})
            continue
        bl = jparse(cli(["board", "list", "--project", proj])) or {}
        boards = ((bl.get("result") or {}).get("boards") or [])
        by_pcb = {b.get("pcbUuid"): b for b in boards}
        if len(boards) != len(exp):
            print("  !! 板数 %s != 映射 %s" % (len(boards), len(exp)), flush=True)
        # 1) Board 名：CLI board rename 自带 readback 验证
        for pcb, target in sorted(exp.items(), key=lambda t: t[1]):
            b = by_pcb.get(pcb)
            if not b:
                fails.append({"group": k, "pcb": pcb, "target": target, "error": "board缺失"})
                continue
            old = b.get("name")
            if old == target:
                continue
            out = cli(["board", "rename", "--project", proj,
                       "--name", old, "--new", target], 180)
            d = jparse(out) or {}
            if not ((d.get("result") or {}).get("ok")):
                print("  BAD board %s: %s -> %s" % (target, old, target))
                print("      %s" % out[-300:].replace("\n", " "))
                fails.append({"group": k, "pcb": pcb, "target": target,
                              "error": "board rename false: %s -> %s" % (old, target)})
                continue
            print("  board %-18s %s -> %s" % (target, old, target), flush=True)
            time.sleep(0.5)
        # 2) 重新读一次实际板名，再改 PCB 名
        bl = jparse(cli(["board", "list", "--project", proj])) or {}
        by_pcb = {b.get("pcbUuid"): b for b in (((bl.get("result") or {}).get("boards") or []))}
        for pcb, target in sorted(exp.items(), key=lambda t: t[1]):
            b = by_pcb.get(pcb)
            if not b:
                continue
            old = b.get("pcbName"); new = target + "_PCB"
            if old == new:
                continue
            res, err = bridge_call(
                "const r=await eda.dmt_Pcb.modifyPcbName(%s,%s);return JSON.stringify({r});"
                % (json.dumps(pcb), json.dumps(new, ensure_ascii=False)), "pcb %s" % new)
            if err or not (res or {}).get("r"):
                print("  BAD pcb %s: %s -> %s err=%s" % (target, old, new, err or res))
                fails.append({"group": k, "pcb": pcb, "target": target,
                              "error": "pcb rename false: %s -> %s" % (old, new)})
                continue
            print("  pcb   %-18s %s -> %s" % (target, old, new), flush=True)
            time.sleep(1)
    print("失败 %d 项" % len(fails), flush=True)
    for f in fails:
        print("ERR", json.dumps(f, ensure_ascii=False), flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
