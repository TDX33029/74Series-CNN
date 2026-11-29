#!/usr/bin/env python3
"""B05~B13 位号重编号 —— 消除跨原板的位号重复。

为什么必须做：
  PCB dump 里 `des` 只是**板内位号**。每块原板都有自己的 `R1`/`R2`/`LEDP1`/`RP1`。
  合并成一个组后，同名位号指向不同器件，导致：
    * 离线闸门 C1 报"重复位号"（B06 107 个、B09 129 个）
    * 闸门 C4 把不同的 R2 当成同一器件 -> 跨板网误判 178 个
    * 渲染时无法区分要放哪个器件
  B04 阶段已踩过同一个坑（原始设计有 117 个重复位号），当时的解法是
  `renum_map.json`。这里做同样的重编号。

重编号规则（保持可读性 + 无冲突）：
  * 器件分类前缀：IC->U, LED->LED, Q->Q, R->R, 其它保留原前缀
  * 已在全组内唯一的位号：**保持原样**（尽量少改，便于人工核对）
  * 有冲突的位号：按「原板序号 + 板内序号」重排，如
      B06-1 的 R2 -> R201, R3 -> R202 ...
      B06-2 的 R2 -> R301 ...
    这样前缀数字 = 原板序号+1，一眼看出归属。
  * 连接器不参与（build 里已排除）

输出：
  `<组>_model_renum.json`   devices 的 ref 已替换，nets 随之更新
  `<组>_renum_map.json`     "原板|原位号" -> 新位号
  `<组>_build.json`         原地更新（front/back 的 ref 也替换）

用法：
  python -I reconcile/renumber_group.py --all
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def prefix_of(kind, ref):
    r = ref or ""
    if kind == "IC":
        return "U"
    if kind == "LED":
        return "LED"
    if kind == "Q":
        return "Q"
    if kind == "R":
        return "R"
    # 其它：取原位号的字母前缀
    p = ""
    for ch in r:
        if ch.isalpha():
            p += ch
        else:
            break
    return p or "X"


def renumber(gname):
    mp = os.path.join(AUTH, "%s_model.json" % gname)
    model = json.load(open(mp, encoding="utf-8"))
    devs = model["devices"]

    # 原板 -> 序号
    boards = []
    for d in devs:
        if d["board"] not in boards:
            boards.append(d["board"])
    boards.sort()
    bno = {b: i + 1 for i, b in enumerate(boards)}

    # 统计每个位号出现次数
    cnt = collections.Counter(d["ref"] for d in devs)
    # 每 (原板) 内各前缀的计数器
    per = collections.defaultdict(lambda: collections.Counter())
    rmap = {}
    for d in devs:
        if cnt[d["ref"]] == 1:
            rmap[(d["board"], d["ref"])] = d["ref"]
        else:
            p = prefix_of(d["kind"], d["ref"])
            per[d["board"]][p] += 1
            n = per[d["board"]][p]
            # 前缀数字 = 原板序号，后接两位序号：R201, R202...
            cand = "%s%d%02d" % (p, bno[d["board"]] + 1, n)
            rmap[(d["board"], d["ref"])] = cand

    # 校验唯一性
    newrefs = collections.Counter()
    for d in devs:
        newrefs[rmap[(d["board"], d["ref"])]] += 1
    dup = [r for r, c in newrefs.items() if c > 1]
    if dup:
        return {"err": "重编号后仍重复: %s" % dup[:10]}, "重编号后仍重复: %s" % dup[:10]

    # 应用
    for d in devs:
        old = d["ref"]
        d["old_ref"] = old
        d["ref"] = rmap[(d["board"], old)]

    json.dump(model, open(os.path.join(AUTH, "%s_model_renum.json" % gname), "w",
                          encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    json.dump({"%s|%s" % k: v for k, v in rmap.items()},
              open(os.path.join(AUTH, "%s_renum_map.json" % gname), "w",
                   encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)

    # build 也要更新（ref 变了）
    bp = os.path.join(AUTH, "%s_build.json" % gname)
    if os.path.exists(bp):
        build = json.load(open(bp, encoding="utf-8"))
        # 建 ref -> newref 映射：build 里的 ref 是旧位号，但同板内可能重名，
        # 需要用 kind + 旧 ref + 出现次序 匹配。build 里每件都带 board 字段。
        # 简单做法：按 (old_ref, board, kind) 匹配
        idx = collections.defaultdict(list)
        for d in devs:
            idx[(d["old_ref"], d["board"], d["kind"])].append(d["ref"])
        used = collections.Counter()
        changed = 0
        for bd in build["boards"]:
            for x in bd["front"] + bd["back"]:
                k = (x["ref"], x["board"], x["kind"])
                lst = idx.get(k)
                if not lst:
                    continue
                i = used[k]
                used[k] += 1
                if i < len(lst):
                    x["old_ref"] = x["ref"]
                    x["ref"] = lst[i]
                    changed += 1
        json.dump(build, open(bp, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
    else:
        changed = 0

    return {"boards": len(boards), "devices": len(devs),
            "renamed": sum(1 for k, v in rmap.items() if k[1] != v),
            "build_updated": changed}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    todo = ([k for k in sp if k != "B04A_CONV1"] if a.all
            else [k for k in sp if k.upper().startswith(a.group.upper())])
    bad = 0
    for gname in todo:
        r, err = renumber(gname)
        if err:
            log("%-14s FAIL %s" % (gname, err))
            bad += 1
        else:
            log("%-14s 原板%-2d 器件%-4d 改名%-4d build更新%-4d"
                % (gname, r["boards"], r["devices"], r["renamed"],
                   r["build_updated"]))
    log("")
    log("%d 组，%d 组失败" % (len(todo), bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
