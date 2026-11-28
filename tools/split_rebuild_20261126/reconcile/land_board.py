#!/usr/bin/env python3
"""按 v3_layout_final 把一块板落地到原理图页 —— 定型版流程。

流程（每一步的顺序都是实测出来的，不可调换）：
  1. doc open <page> --window <win>      不用 --doc（内部走 pages.list，会压断连接器）
  2. sch clear                            从干净页开始
  3. place × N                            坐标来自 v3_layout_final
  4. sch save                             位号改写发生在 save 时，必须先 save
  5. list 读回 → 按坐标配对 → modify 改名 → sch save
  6. autoconnect --spec <整页> --replace   一次提交全板连接
  7. sch save                             **连接也必须 save 才持久化**
  8. list --include-pins 校验

若 connector 死亡：重启 EDA 后从 journal 断点续跑（--resume）。

用法：
  python -I -m reconcile.land_board --board B08-5_FC1-2 --page <uuid> --window <win>
  python -I -m reconcile.land_board --board X --page <uuid> --window <win> --resume
  python -I -m reconcile.land_board --board X --page <uuid> --window <win> --verify-only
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
LAYOUT = os.path.join(ROOT, "v3_layout_final")
SUBS = os.path.join(ROOT, "v3_device_substitutes.json")
NETDIR = os.path.join(ROOT, "split_netlists_v3")
WORK = os.path.join(ROOT, ".work", "land")

CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
CONN_FP = "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"
CONN_DEV = "0b58c6d6f14741e481378bf157344802"


def sh(args, timeout=180):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    try:
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "LOCAL_TIMEOUT"
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def as_json(out):
    i = out.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(out[i:])[0]
    except Exception:
        return None


def netlist_parttypes(board):
    p = os.path.join(NETDIR, board + ".txt")
    out = {}
    if not os.path.isfile(p):
        return out
    t = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(
            r"\[\nDESIGNATOR\n(.+?)\nFOOTPRINT\n(.+?)\nPARTTYPE\n(.+?)\n", t):
        out[m.group(1).strip()] = (m.group(3).strip(), m.group(2).strip())
    return out


def resolve(ref, pf, pt, ident, sub):
    if ref.startswith("J_") or pf == CONN_FP:
        return CONN_LIB, CONN_DEV
    hit = ident.get("%s|%s" % (pt, pf))
    if not hit:
        cands = [v for k, v in ident.items() if k.endswith("|" + pf)]
        if len({c["deviceUuid"] for c in cands}) == 1:
            hit = cands[0]
    if not hit:
        return None, None
    du = hit["deviceUuid"]
    if du in sub:
        du = sub[du]["uuid"]
    return hit["libraryUuid"], du


def jr(path):
    return json.load(open(path, encoding="utf-8")) if os.path.isfile(path) else None


def jw(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)


class Run:
    def __init__(self, board, page, window, page_index):
        self.board, self.page, self.window = board, page, window
        self.pidx = page_index
        self.jpath = os.path.join(WORK, "%s.p%d.json" % (board, page_index))
        self.j = jr(self.jpath) or {"placed": [], "renamed": False,
                                    "connected": False, "cleared": False}
        self.failed = []

    def save(self):
        jw(self.jpath, self.j)

    def mark(self, key, val):
        self.j[key] = val
        self.save()


def step_clear(run, resume):
    if resume and run.j.get("cleared"):
        print("  clear: 已完成，跳过")
        return True
    ok, out = sh(["easyeda", "sch", "clear", "--window", run.window], timeout=240)
    if ok and '"ok": true' in out:
        run.mark("cleared", True)
        print("  clear: ok")
        return True
    print("  clear: FAIL")
    run.failed.append("clear")
    return False


def step_place(run, placements, resume):
    ident = json.load(open(os.path.join(ROOT, "v3_device_identity.json"),
                           encoding="utf-8"))
    sub = json.load(open(SUBS, encoding="utf-8"))["substitutes"]
    ref2pf = netlist_parttypes(run.board)
    done = set(run.j.get("placed") or []) if resume else set()
    okn = 0
    for pl in placements:
        ref = pl["designator"]
        if ref in done:
            okn += 1
            continue
        pt, pf = ref2pf.get(ref, ("", ""))
        lu, du = resolve(ref, pf, pt, ident, sub)
        if not du:
            print("    !! %s 无法解析身份 (%s|%s)" % (ref, pt, pf))
            run.failed.append("resolve:%s" % ref)
            continue
        ok, out = sh(["easyeda", "sch", "place", "--lib", lu, "--uuid", du,
                      "--x", str(int(pl["x"])), "--y", str(int(pl["y"])),
                      "--designator", ref, "--window", run.window], timeout=120)
        if ok and '"ok": true' in out:
            okn += 1
            run.j["placed"] = list(done | {ref})
            run.save()
            done.add(ref)
        else:
            run.failed.append("place:%s" % ref)
            print("    FAIL place %s" % ref)
    print("  place: %d/%d" % (okn, len(placements)))
    return okn == len(placements)


def read_components(run):
    ok, out = sh(["easyeda", "sch", "list", "--include-pins",
                  "--window", run.window], timeout=300)
    if not ok:
        return None
    d = as_json(out)
    if not d or not d.get("result"):
        return None
    return [c for c in d["result"].get("components") or []
            if c.get("componentType") == "part"]


def step_fix_designators(run, placements, resume):
    if resume and run.j.get("renamed"):
        print("  改名: 已完成，跳过")
        return True
    sh(["easyeda", "sch", "save", "--window", run.window], timeout=240)
    comps = read_components(run)
    if comps is None:
        print("  改名: 读回失败")
        run.failed.append("rename-read")
        return False
    bypos = {}
    for c in comps:
        if c.get("x") is None or c.get("y") is None:
            continue
        bypos[(int(c["x"]), int(c["y"]))] = c
    n = 0
    for pl in placements:
        c = bypos.get((int(pl["x"]), int(pl["y"])))
        if not c or c.get("designator") == pl["designator"]:
            continue
        ok, out = sh(["easyeda", "sch", "modify", "--id", c["primitiveId"],
                      "--designator", pl["designator"],
                      "--window", run.window], timeout=120)
        if ok and '"ok": true' in out:
            n += 1
        else:
            run.failed.append("rename:%s" % pl["designator"])
    print("  改名: %d 个" % n)
    if n:
        sh(["easyeda", "sch", "save", "--window", run.window], timeout=240)
    run.mark("renamed", True)
    return True


def build_spec(run, placements):
    conns = []
    for pl in placements:
        for p in pl["pins"]:
            net = p.get("net") or ""
            if not net:
                continue
            conns.append({"pin": "%s:%s" % (pl["designator"], p["number"]),
                          "kind": "net_port_bi", "net": net})
    path = os.path.join(WORK, "%s.p%d.spec.json" % (run.board, run.pidx))
    jw(path, {"connections": conns, "rules": {}})
    return path, len(conns)


def step_connect(run, placements, resume):
    path, n = build_spec(run, placements)
    if resume and run.j.get("connected"):
        print("  connect: 已完成，跳过（%d 连接）" % n)
        return True
    print("  connect: 提交 %d 连接 ..." % n)
    ok, out = sh(["easyeda", "sch", "autoconnect", "--spec", path,
                  "--replace", "--window", run.window], timeout=560)
    d = as_json(out)
    if d:
        ns = len(d.get("succeeded") or [])
        nf = d.get("failed") or []
        print("  connect: 落地 %d，未完成 %d" % (ns, len(nf)))
        if nf:
            run.failed.extend(["conn:%s" % x for x in nf[:40]])
        # 只要落地数 > 0 就认为部分成功，仍要 save 保住已连的
        sh(["easyeda", "sch", "save", "--window", run.window], timeout=240)
        run.mark("connected", len(nf) == 0)
        return len(nf) == 0
    print("  connect: 无 JSON 返回 (ok=%s)" % ok)
    run.failed.append("connect-nodata")
    return False


def step_verify(run, placements):
    comps = read_components(run)
    if comps is None:
        print("  校验: 读回失败")
        return False
    have = {}
    for c in comps:
        for p in c.get("pins") or []:
            if p.get("net"):
                have["%s:%s" % (c["designator"], p["pinNumber"])] = p["net"]
    want = {}
    for pl in placements:
        for p in pl["pins"]:
            if p.get("net"):
                want["%s:%s" % (pl["designator"], p["number"])] = p["net"]
    good = sum(1 for k, v in want.items() if have.get(k) == v)
    print("  校验: 计划 %d 连接，已连对上 %d" % (len(want), good))
    # 位号校验
    des_ok = sum(1 for pl in placements
                 if any(c.get("designator") == pl["designator"] for c in comps))
    print("  校验: 器件 %d/%d 位号正确" % (des_ok, len(placements)))
    return good == len(want) and des_ok == len(placements)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--page", required=True)
    ap.add_argument("--window", required=True)
    ap.add_argument("--page-index", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--no-clear", action="store_true")
    a = ap.parse_args()

    lay = json.load(open(os.path.join(LAYOUT, a.board + ".json"), encoding="utf-8"))
    if a.page_index >= len(lay["pages"]):
        print("!! %s 只有 %d 页" % (a.board, len(lay["pages"])))
        return 2
    placements = lay["pages"][a.page_index]["placements"]
    run = Run(a.board, a.page, a.window, a.page_index)

    print("=== %s 第 %d 页 / %d 器件 / page=%s"
          % (a.board, a.page_index, len(placements), a.page))

    if a.verify_only:
        ok = step_verify(run, placements)
        return 0 if ok else 1

    if not a.no_clear:
        step_clear(run, a.resume)
    step_place(run, placements, a.resume)
    step_fix_designators(run, placements, a.resume)
    step_connect(run, placements, a.resume)
    ok = step_verify(run, placements)

    print("=" * 56)
    print("failures: %d" % len(run.failed))
    if run.failed:
        print("  ", ", ".join(run.failed[:15]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
