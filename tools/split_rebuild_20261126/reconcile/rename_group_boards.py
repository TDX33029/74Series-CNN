#!/usr/bin/env python3
"""按 split_projects.json 的装配顺序重命名 Board 组合 + 绑定的 PCB 文档。

B05~B13 的板名默认是 Board2..BoardN，装配时没有顺序；本脚本用
`dmt_Board.modifyBoardName`（官方桥直调，CLI 的 board rename 在部分工程返回 false）
和 `dmt_Pcb.modifyPcbName` 把板名/PCB 名统一成 B05A-1_POOL1 这类目标名。

用法：
  python -I reconcile/rename_group_boards.py --group B05
  python -I reconcile/rename_group_boards.py --all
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
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
TOOLS = os.path.dirname(ROOT)
# tools/bridge_run.py is at repo/tools/bridge_run.py; ROOT is tools/split_rebuild_20261126
BRIDGE = os.path.join(TOOLS, "bridge_run.py")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(p, o):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def cli(args, timeout=300):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV,
                       timeout=timeout)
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
    out = cli(["health"], 120)
    d = jparse(out) or {}
    ws = (((d.get("found") or {}).get("raw") or {}).get("windows") or [])
    for w in ws:
        if w.get("windowId"):
            return w["windowId"]
    return None


def run_js(code):
    tmp = os.path.join(ROOT, ".work", "rename_board_batch.js")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(code)
    r = subprocess.run([sys.executable, "-I", BRIDGE, tmp],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=os.path.dirname(BRIDGE))
    if r.returncode != 0:
        return None, (r.stdout or "") + (r.stderr or "")
    s = (r.stdout or "").strip()
    i = s.find("[")
    if i < 0:
        return None, s[-800:]
    try:
        return json.JSONDecoder().raw_decode(s[i:])[0], None
    except Exception as e:
        return None, "bad json: %s %s" % (e, s[-400:])


def rename_group(key, rec):
    project = rec.get("uuid")
    if not project:
        return [{"group": key, "error": "no project uuid"}]
    boards = rec.get("boards") or {}
    target_by_pcb = {v.get("p"): (name, v) for name, v in boards.items()
                     if v.get("p")}
    w = cur_window()
    if not w:
        return [{"group": key, "error": "no EDA window"}]
    print("== %s (%s)" % (key, project), flush=True)
    out = cli(["project", "open", "--window", w, "--project-uuid", project,
               "--allow-discard-unsaved"], 600)
    if '"opened": true' not in out:
        return [{"group": key, "error": "project open failed: " + out[-400:]}]
    time.sleep(2)

    blist = jparse(cli(["board", "list", "--project", project], 300)) or {}
    rows = (blist.get("result") or {}).get("boards") or []
    pairs = []
    for r in rows:
        pcb = r.get("pcbUuid")
        tgt = target_by_pcb.get(pcb)
        if not tgt:
            continue
        name = tgt[0]
        pairs.append({"old": r.get("name"), "new": name, "pcb": pcb,
                      "pcb_new": name + "_PCB"})
    # 按 BxxA-N 的数字排序，装配顺序明确
    def sortkey(p):
        m = re.search(r"-(\d+)_", p["new"])
        return (p["new"].split("-")[0], int(m.group(1)) if m else 999)
    pairs.sort(key=sortkey)
    if not pairs:
        return [{"group": key, "error": "no board matched split_projects"}]

    # 官方桥单次请求 90s 超时；板改名会触发工程刷新，必须一板一请求。
    data = []
    for it in pairs:
        code = """
const it = %s;
const sleep = ms => new Promise(r => setTimeout(r, ms));
let b = null;
if (it.old !== it.new) {
  b = await eda.dmt_Board.modifyBoardName(it.old, it.new);
  await sleep(300);
}
const bi = await eda.dmt_Board.getBoardInfo(it.new);
const p = await eda.dmt_Pcb.modifyPcbName(it.pcb, it.pcb_new);
await sleep(300);
const pi = await eda.dmt_Pcb.getPcbInfo(it.pcb);
return JSON.stringify({old: it.old, new: it.new, pcb: it.pcb, pcb_new: it.pcb_new,
  board_ret: b, board_name: bi && bi.name,
  pcb_ret: p, pcb_name: pi && pi.name});
""" % json.dumps(it, ensure_ascii=False)
        result, err = run_js(code)
        if err:
            data.append({"group": key, "error": "bridge[%s]: %s" % (it["new"], err)})
            break
        x = json.loads(result) if isinstance(result, str) else result
        data.append(x)
        print("  %s -> board=%s pcb=%s" % (x["new"], x.get("board_name"),
                                           x.get("pcb_name")), flush=True)
        rec["boards"][x["new"]]["board_name_in_eda"] = x.get("board_name") or x["new"]
        rec["boards"][x["new"]]["pcb_name_in_eda"] = x.get("pcb_name") or ""
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default=None)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    path = os.path.join(AUTH, "split_projects.json")
    sp = load(path)
    keys = [k for k in sp if re.match(r"B(0[5-9]|1[0-3])A_", k)]
    if a.group:
        keys = [k for k in keys if k.upper().startswith(a.group.upper())]
    if not keys:
        print("no group matched")
        return 2
    allres = []
    for k in keys:
        rec = sp[k]
        allres.extend(rename_group(k, rec))
        save(path, sp)  # 每组落盘，进程中断也不丢已完成状态
    errs = [x for x in allres if x.get("error")]
    print("完成 %d 项，错误 %d" % (len(allres), len(errs)))
    for x in errs:
        print("ERR", x)
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
