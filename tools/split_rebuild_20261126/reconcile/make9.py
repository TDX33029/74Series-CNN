#!/usr/bin/env python3
"""在干净的 B04A_CONV1 项目里建 9 块板。

安全策略（针对旧项目里踩过的两次事故）：
  1. 建板前记录**全部文档 uuid 集合**（板/图纸/PCB 分别记录）
  2. 调 createBoard()
  3. 建后重取，只有**新出现的 uuid** 才算新板 —— 不看名称、不看组合
  4. 若没有新 uuid 出现，判定 createBoard 复用了孤儿文档，立即报告并停止
  5. 改名用 modifyBoardName(newName, target)，改名后按 uuid 回读验证
     （按 uuid 认板，不按名字，避免改错）
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

N = 9
PREFIX = "B04A"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   ".work", "auth", "b04a_boards.json")


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def state():
    return br.ex("""
    var bs = await eda.dmt_Board.getAllBoardsInfo();
    var ss = await eda.dmt_Schematic.getAllSchematicsInfo();
    var ps = await eda.dmt_Pcb.getAllPcbsInfo();
    return {
      boards: bs.map(function(b){return {n:b.name,u:b.uuid,
        s:(b.schematic||{}).uuid,p:(b.pcb||{}).uuid};}),
      schs: ss.map(function(x){return {n:x.name,u:x.uuid};}),
      pcbs: ps.map(function(x){return {n:x.name,u:x.uuid};})
    };
    """, timeout=180)


def target_names():
    return ["%s-%d_CONV1" % (PREFIX, i) for i in range(1, N + 1)]


def main():
    st = state()
    log("=" * 80)
    log("建 9 块板   项目 B04A_CONV1")
    log("=" * 80)
    log("  起始: 板 %d  图 %d  PCB %d"
        % (len(st["boards"]), len(st["schs"]), len(st["pcbs"])))

    names = target_names()
    have = {b["n"]: b for b in st["boards"]}

    # 第一个空板直接改名，其余新建
    first = None
    for b in st["boards"]:
        if b["n"].startswith("Board") and not any(
                x["n"].startswith(PREFIX) for x in st["boards"]):
            first = b
            break

    mapping = {}

    if first and names:
        r = br.ex("""
        var ok = await eda.dmt_Board.modifyBoardName(%s, %s);
        return ok;
        """ % (json.dumps(first["n"]), json.dumps(names[0])), timeout=120)
        st2 = state()
        got = [b for b in st2["boards"] if b["u"] == first["u"]]
        if got and got[0]["n"] == names[0]:
            log("  改名 %s -> %s  OK" % (first["n"], names[0]))
            mapping[names[0]] = got[0]
            st = st2
        else:
            log("  改名 %s -> %s  失败(返回 %s)，保留原名 %s"
                % (first["n"], names[0], r, got[0]["n"] if got else "?"))
            st = st2
        todo = names[1:]
    else:
        todo = names

    for nm in todo:
        before_b = {x["u"] for x in st["boards"]}
        before_s = {x["u"] for x in st["schs"]}
        before_p = {x["u"] for x in st["pcbs"]}
        br.ex("return await eda.dmt_Board.createBoard();", timeout=150)
        st = state()
        new_b = [x for x in st["boards"] if x["u"] not in before_b]
        new_s = [x for x in st["schs"] if x["u"] not in before_s]
        new_p = [x for x in st["pcbs"] if x["u"] not in before_p]
        if not new_b or not new_s or not new_p:
            log("  !! %s: 未产生新文档 (板+%d 图+%d PCB+%d) -> createBoard 复用了孤儿文档，停止"
                % (nm, len(new_b), len(new_s), len(new_p)))
            break
        nb = new_b[0]
        r = br.ex("""
        var ok = await eda.dmt_Board.modifyBoardName(%s, %s);
        return ok;
        """ % (json.dumps(nb["n"]), json.dumps(nm)), timeout=120)
        st = state()
        got = [x for x in st["boards"] if x["u"] == nb["u"]]
        if got and got[0]["n"] == nm:
            log("  新建 -> %-16s sch=%s pcb=%s" % (nm, got[0]["s"], got[0]["p"]))
            mapping[nm] = got[0]
        else:
            log("  新建 -> %-16s 改名失败，实际名 %s"
                % (nm, got[0]["n"] if got else "?"))

    # 最终校验
    st = state()
    sch = {}
    pcb = {}
    for b in st["boards"]:
        sch.setdefault(b["s"], []).append(b["n"])
        pcb.setdefault(b["p"], []).append(b["n"])
    dup_s = {k: v for k, v in sch.items() if len(v) > 1}
    dup_p = {k: v for k, v in pcb.items() if len(v) > 1}

    log("")
    log("=" * 80)
    log("结果: 板 %d  图 %d  PCB %d" % (len(st["boards"]), len(st["schs"]), len(st["pcbs"])))
    for b in sorted(st["boards"], key=lambda x: x["n"]):
        log("  %-16s sch=%s pcb=%s" % (b["n"], b["s"], b["p"]))
    log("")
    log("  共享图纸: %s" % ("无" if not dup_s else json.dumps(dup_s, ensure_ascii=False)))
    log("  共享PCB : %s" % ("无" if not dup_p else json.dumps(dup_p, ensure_ascii=False)))

    ok = (len(st["boards"]) >= N and not dup_s and not dup_p)
    log("  校验: %s" % ("通过" if ok else "未达标"))

    json.dump(mapping, open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("  -> %s" % OUT)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
