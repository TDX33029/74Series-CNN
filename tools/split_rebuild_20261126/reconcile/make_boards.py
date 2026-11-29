#!/usr/bin/env python3
"""建 9 块干净的 B04B-1..9 板，每块都验证文档全新且唯一。

关键约束（本会话踩过的坑）：
  - modifyBoardName(originalName, newName) 第一个参数是**板名**，不是 uuid。
    传 uuid 会落空或改错板。
  - createBoard() 有时会复用项目里的孤儿文档，所以每建一块必须回读
    sch/pcb uuid，确认它与任何现有板都不重复，且页数为 1（新板自带单页）。
  - 建板后不要马上改下一块的名字；每次操作完立即回读。

用法：
  python -I reconcile/make_boards.py              # 建/改名到 9 块
  python -I reconcile/make_boards.py --check      # 只检查现状
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

N = 9
PREFIX = "B04B"
STATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     ".work", "auth", "b04b_boards.json")


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def snap():
    return br.ex("""
    var bs = await eda.dmt_Board.getAllBoardsInfo();
    return bs.map(function(b){
      return {n:b.name, u:b.uuid, s:(b.schematic||{}).uuid, p:(b.pcb||{}).uuid,
              pg:((b.schematic||{}).page||[]).map(function(x){return {n:x.name,u:x.uuid};})};
    });
    """, timeout=120) or []


def targets():
    return ["%s-%d_CONV1" % (PREFIX, i) for i in range(1, N + 1)]


def verify(bs):
    """返回 (ok, problems, mapping)"""
    probs = []
    byname = {}
    for b in bs:
        byname.setdefault(b["n"], []).append(b)
    for n, lst in byname.items():
        if len(lst) > 1:
            probs.append("板名重复: %s x%d" % (n, len(lst)))
    sch, pcb = {}, {}
    for b in bs:
        sch.setdefault(b["s"], []).append(b["n"])
        pcb.setdefault(b["p"], []).append(b["n"])
    for k, v in sch.items():
        if len(v) > 1:
            probs.append("图纸共享: %s <- %s" % (k, v))
    for k, v in pcb.items():
        if len(v) > 1:
            probs.append("PCB 共享: %s <- %s" % (k, v))
    mapping = {}
    for n in targets():
        lst = byname.get(n) or []
        if not lst:
            probs.append("缺板: %s" % n)
            continue
        mapping[n] = lst[0]
    return (not probs), probs, mapping


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    bs = snap()
    log("=" * 80)
    log("B04B 建板    当前板数 %d" % len(bs))
    log("=" * 80)

    want = targets()
    have = {b["n"] for b in bs}
    missing = [n for n in want if n not in have]
    log("  目标 %d 块，已有 %d 块，缺 %d 块"
        % (len(want), len(want) - len(missing), len(missing)))

    if a.check:
        ok, probs, mapping = verify(bs)
        for n in want:
            if n in mapping:
                m = mapping[n]
                log("  %-16s sch=%s pcb=%s pages=%d"
                    % (n, m["s"], m["p"], len(m["pg"])))
        log("")
        log("  校验: %s" % ("通过" if ok else "失败"))
        for p in probs:
            log("    - %s" % p)
        return 0 if ok else 1

    # 可复用的空板（名字形如 BoardN，1 页）
    free = [b for b in bs if b["n"].startswith("Board") and len(b["pg"]) <= 1]
    free.sort(key=lambda b: b["n"])
    log("  可复用的空板: %s" % [b["n"] for b in free])

    # 先改名复用
    for n in missing[:]:
        if not free:
            break
        src = free.pop(0)
        r = br.ex("""
        var ok = await eda.dmt_Board.modifyBoardName(%s, %s);
        return ok;
        """ % (json.dumps(src["n"]), json.dumps(n)), timeout=120)
        log("  改名 %-10s -> %-16s  %s" % (src["n"], n, r))
        missing.remove(n)
        bs = snap()

    # 再新建
    for n in missing:
        before = {(b["s"], b["p"]) for b in bs}
        br.ex("return await eda.dmt_Board.createBoard();", timeout=120)
        bs = snap()
        after = [b for b in bs if (b["s"], b["p"]) not in before]
        if not after:
            log("  !! 建板失败，createBoard 未产生新文档")
            continue
        nb = after[0]
        r = br.ex("""
        var ok = await eda.dmt_Board.modifyBoardName(%s, %s);
        return ok;
        """ % (json.dumps(nb["n"]), json.dumps(n)), timeout=120)
        log("  新建 %-10s -> %-16s  sch=%s pcb=%s  %s"
            % (nb["n"], n, nb["s"], nb["p"], r))
        bs = snap()

    ok, probs, mapping = verify(bs)
    log("")
    log("=" * 80)
    log("结果  板数 %d" % len(bs))
    for n in targets():
        if n in mapping:
            m = mapping[n]
            log("  %-16s sch=%s pcb=%s pages=%d"
                % (n, m["s"], m["p"], len(m["pg"])))
    log("")
    log("  校验: %s" % ("通过" if ok else "失败"))
    for p in probs:
        log("    - %s" % p)

    json.dump({"boards": mapping}, open(STATE, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("  -> %s" % STATE)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
