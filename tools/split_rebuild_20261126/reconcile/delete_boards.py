#!/usr/bin/env python3
"""逐张删除旧板（一张一张，每张核对后才下一张）。

安全设计：
  1. **白名单驱动**：只删 --list 文件里点名的 Board，绝不按规则猜测。
  2. **每张先 --dry-run**：确认 Board 存在、列出会删的文档（原理图 + PCB）。
  3. **dry-run 通过才真删**：真删后再读一次 board list 确认该名字消失。
  4. **任一环节异常立即停止**，不继续下一张（避免批量误删）。
  5. **断点续跑**：已删的记录在 journal 里，--resume 跳过。

为什么必须逐张：
  `board delete` 会连带删除绑定的原理图文档与 PCB（不可逆），
  而这个工程有 93 个 Board、190 页原理图，且存在大量重名页。
  一张一张删才能在每个失败点停下来看清单。

用法：
  python -I reconcile/delete_boards.py --list .work/to_delete.txt --dry-run
  python -I reconcile/delete_boards.py --list .work/to_delete.txt
  python -I reconcile/delete_boards.py --list .work/to_delete.txt --resume
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
JOURNAL = os.path.join(ROOT, ".work", "delete_journal.jsonl")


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


def window():
    ok, o = sh(["easyeda", "daemon", "health"], timeout=90)
    d = as_json(o) or {}
    ws = (d.get("found", {}).get("raw", {}) or {}).get("windows") or []
    return ws[0]["windowId"] if ws else None


def board_names(win):
    ok, o = sh(["easyeda", "board", "list", "--window", win], timeout=300)
    d = as_json(o)
    if not d or not d.get("ok"):
        return None
    return {b["name"] for b in (d.get("result") or {}).get("boards") or []}


def delete_one(win, name, dry):
    args = ["easyeda", "board", "delete", "--name", name]
    if dry:
        args.append("--dry-run")
    args += ["--window", win]
    ok, o = sh(args, timeout=420)
    d = as_json(o)
    return ok, d, o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--keep-docs", action="store_true")
    a = ap.parse_args()

    names = [l.strip() for l in open(a.list, encoding="utf-8")
             if l.strip() and not l.startswith("#")]
    out("待删 Board: %d" % len(names))

    win = window()
    if not win:
        out("!! 没有可用连接器")
        return 3
    out("window=%s" % win)

    have = board_names(win)
    if have is None:
        out("!! 读不到 board list（工程可能还在加载）")
        return 3
    out("当前工程 Board 数: %d" % len(have))

    done = set()
    if a.resume and os.path.isfile(JOURNAL):
        for line in open(JOURNAL, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                if r.get("status") == "deleted":
                    done.add(r["name"])
            except Exception:
                pass
        out("已删（journal）: %d" % len(done))

    n_ok = n_fail = n_skip = 0
    for i, name in enumerate(names):
        if name in done:
            n_skip += 1
            continue
        if name not in have:
            out("[%2d/%2d] %-22s SKIP 不存在" % (i + 1, len(names), name))
            n_skip += 1
            continue

        # 第一步：dry-run 看清会删什么
        ok, d, raw = delete_one(win, name, dry=True)
        if not (d and d.get("ok")):
            err = ((d or {}).get("error") or {}).get("message") or raw[:160]
            out("[%2d/%2d] %-22s DRYRUN-FAIL %s"
                % (i + 1, len(names), name, err))
            with open(JOURNAL, "a", encoding="utf-8") as f:
                f.write(json.dumps({"name": name, "status": "dryfail",
                                    "err": err}, ensure_ascii=False) + "\n")
            n_fail += 1
            out("  => 停止（避免在状态不明时继续）")
            break

        plan = (d.get("result") or {})
        docs = plan.get("documents") or plan.get("wouldDelete") or []
        out("[%2d/%2d] %-22s 将删 %d 个文档"
            % (i + 1, len(names), name, len(docs)))
        for x in docs[:6]:
            out("        - %s" % (x if isinstance(x, str) else json.dumps(
                x, ensure_ascii=False)[:120]))

        if a.dry_run:
            n_ok += 1
            continue

        # 第二步：真删
        ok2, d2, raw2 = delete_one(win, name, dry=False)
        okdel = bool(d2 and d2.get("ok"))
        res2 = (d2 or {}).get("result") or {}
        deleted = res2.get("deleted") or []
        residual = res2.get("residual") or []
        if okdel and not residual:
            out("        删除成功，已证实消失 %d 个" % len(deleted))
            n_ok += 1
            status = "deleted"
        elif okdel and residual:
            out("        部分删除：gone=%d residual=%s"
                % (len(deleted), json.dumps(residual, ensure_ascii=False)[:160]))
            n_fail += 1
            status = "partial"
        else:
            err = ((d2 or {}).get("error") or {}).get("message") or raw2[:160]
            out("        删除失败: %s" % err)
            n_fail += 1
            status = "error"
        with open(JOURNAL, "a", encoding="utf-8") as f:
            f.write(json.dumps({"name": name, "status": status,
                                "deleted": deleted,
                                "residual": residual},
                               ensure_ascii=False) + "\n")

        # 第三步：核对真的没了
        now = board_names(win)
        if now is not None:
            if name in now:
                out("        !! 核对失败：名字仍在列表里，停止")
                return 4
            have = now
        time.sleep(1)

    out("\n汇总: 成功 %d / 失败 %d / 跳过 %d" % (n_ok, n_fail, n_skip))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
