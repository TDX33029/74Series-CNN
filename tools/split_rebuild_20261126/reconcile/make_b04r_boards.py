#!/usr/bin/env python3
"""用官方 dmt_Board.createBoard() 建 B04R 的 11 块空板。

CLI `board new` 在 V4.1.105 会在 createPcb 处失败并回滚（实测 2026-11-29），
官方 API 的 createBoard() 无参调用可一次建出 原理图+图页+PCB 三件套。
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
SP = os.path.join(AUTH, "split_projects.json")


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(p, o):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def main():
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 11
    sp = load(SP)
    g = sp["B04R_CONV1"]
    rec = g.setdefault("boards", {})
    for i in range(1, want + 1):
        key = "B04R_CONV1-%d" % i
        if key in rec and rec[key].get("pg"):
            log("%-16s 已有 pg=%s" % (key, rec[key]["pg"]))
            continue
        r = br.ex("""
        var name=await eda.dmt_Board.createBoard();
        if(!name) return {err:'createBoard undefined'};
        var bs=await eda.dmt_Board.getAllBoardsInfo();
        var b=bs.find(function(x){return x.name===name;});
        if(!b || !b.schematic || !b.pcb) return {err:'readback',name:name,b:b};
        return {name:name, s:b.schematic.uuid, p:b.pcb.uuid,
                pg:(b.schematic.page&&b.schematic.page[0]||{}).uuid,
                pageName:(b.schematic.page&&b.schematic.page[0]||{}).name};
        """, attempts=3, timeout=180)
        if not r or r.get("err") or not r.get("pg"):
            log("!! %s 建板失败: %s" % (key, r))
            return 1
        rec[key] = {"s": r["s"], "p": r["p"], "pg": r["pg"],
                    "board_name_in_eda": r.get("name"),
                    "page_name": r.get("pageName")}
        g["boards"] = rec
        save(SP, sp)
        log("%-16s EDA=%s pg=%s pcb=%s" % (key, r.get("name"), r["pg"], r["p"]))
    log("-> %d 块已记录" % len(rec))
    return 0


if __name__ == "__main__":
    sys.exit(main())
