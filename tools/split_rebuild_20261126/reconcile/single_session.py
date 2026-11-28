#!/usr/bin/env python3
"""单会话落地：一次 EDA 会话内完成 place → save → rename → save → 分批连接 → 每批 save。

实测约束（本工程 188 页 / 92 PCB）：
  * connector 连续写 30-80 次后必然死亡且不自愈，只能重启 EDA
  * 未 `sch save` 的一切改动在 connector 死亡后全部丢失
  * `primitiveId` 每次 EDA 重启都会变，不能用缓存
  * 一次性提交 218 条 autoconnect 会跑 63 秒并把 connector 拖死，
    导致随后的 save 失败 → 连接全丢

因此本脚本的策略：
  1. 所有阶段都在**同一会话**内完成
  2. 每一批（默认 20 条）连接后立刻 save —— 即使 connector 随后死亡，
     已 save 的连接不会丢
  3. 每批之前检查 connector；已死则记录断点退出（由外层驱动重启后续跑）

用法：
  python -I -m reconcile.single_session --board B08-5_FC1-2 --page <uuid> --window <win>
  python -I -m reconcile.single_session --board X --page <uuid> --window <win> --batch 20
  python -I -m reconcile.single_session --board X --page <uuid> --window <win> --stage connect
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
WORK = os.path.join(ROOT, ".work", "ss")

CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
CONN_FP = "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"
CONN_DEV = "0b58c6d6f14741e481378bf157344802"


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def sh(args, timeout=180):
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


def alive(win):
    ok, o = sh(["easyeda", "project", "info", "--window", win], timeout=45)
    return ok and '"ok": true' in o


def save(win):
    ok, o = sh(["easyeda", "sch", "save", "--window", win], timeout=240)
    return '"saved": true' in o


def read_parts(win):
    ok, o = sh(["easyeda", "sch", "list", "--include-pins",
                "--window", win], timeout=300)
    if not ok:
        return None
    d = as_json(o)
    if not d or not d.get("result"):
        return None
    return [c for c in d["result"].get("components") or []
            if c.get("componentType") == "part"]


def netlist_parttypes(board):
    p = os.path.join(NETDIR, board + ".txt")
    out_ = {}
    if not os.path.isfile(p):
        return out_
    t = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(
            r"\[\nDESIGNATOR\n(.+?)\nFOOTPRINT\n(.+?)\nPARTTYPE\n(.+?)\n", t):
        out_[m.group(1).strip()] = (m.group(3).strip(), m.group(2).strip())
    return out_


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


def jpath(board, pidx, tag):
    return os.path.join(WORK, "%s.p%d.%s.json" % (board, pidx, tag))


def jload(p):
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else {}


def jsave(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(o, open(p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--page", required=True)
    ap.add_argument("--window", required=True)
    ap.add_argument("--page-index", type=int, default=0)
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--stage", default="all",
                    choices=["all", "place", "rename", "connect", "verify"])
    a = ap.parse_args()

    lay = json.load(open(os.path.join(LAYOUT, a.board + ".json"),
                         encoding="utf-8"))
    placements = lay["pages"][a.page_index]["placements"]
    st = jpath(a.board, a.page_index, "state")
    S = jload(st)
    S.setdefault("placed", [])
    S.setdefault("renamed", False)
    S.setdefault("conn_done", [])   # 已成功提交过的 pin 列表

    if not alive(a.window):
        out("!! connector 不可用，先重启 EDA")
        return 3

    # ---------- place ----------
    if a.stage in ("all", "place"):
        ident = json.load(open(os.path.join(ROOT, "v3_device_identity.json"),
                               encoding="utf-8"))
        sub = json.load(open(SUBS, encoding="utf-8"))["substitutes"]
        ref2pf = netlist_parttypes(a.board)
        done = set(S["placed"])
        okn = 0
        for pl in placements:
            ref = pl["designator"]
            if ref in done:
                okn += 1
                continue
            if not alive(a.window):
                out("  !! connector 死亡，place 中断于 %s（已 %d 个）" % (ref, okn))
                jsave(st, S)
                return 4
            pt, pf = ref2pf.get(ref, ("", ""))
            lu, du = resolve(ref, pf, pt, ident, sub)
            if not du:
                out("  !! %s 无法解析身份" % ref)
                continue
            ok, o = sh(["easyeda", "sch", "place", "--lib", lu, "--uuid", du,
                        "--x", str(int(pl["x"])), "--y", str(int(pl["y"])),
                        "--designator", ref, "--window", a.window],
                       timeout=120)
            if ok and '"ok": true' in o:
                okn += 1
                S["placed"] = sorted(done | {ref})
                done.add(ref)
                jsave(st, S)
            else:
                out("  FAIL place %s" % ref)
        out("  place: %d/%d" % (okn, len(placements)))
        # 注意：这里**不 save**。save 会触发宿主重编号，
        # 而 rename 阶段在内存态就能按坐标对上（位号此时还是 --designator 设的值）。
        # 正确顺序是 place -> rename(内存态) -> save。

    # ---------- rename ----------
    if a.stage in ("all", "rename"):
        if S.get("renamed"):
            out("  rename: 已标记完成，跳过")
        else:
            # 不 save 就读回：此时是内存态，位号还是 --designator 设的值。
            # 若此处 save，宿主会重编号，反而要额外改名。
            parts = read_parts(a.window)
            if parts is None:
                out("  !! 读回失败，rename 中止")
                return 4
            bypos = {}
            for c in parts:
                if c.get("x") is None or c.get("y") is None:
                    continue
                bypos[(int(c["x"]), int(c["y"]))] = c
            n = 0
            for pl in placements:
                c = bypos.get((int(pl["x"]), int(pl["y"])))
                if not c or c.get("designator") == pl["designator"]:
                    continue
                if not alive(a.window):
                    out("  !! connector 死亡，rename 中断（已 %d 个）" % n)
                    return 4
                ok, o = sh(["easyeda", "sch", "modify", "--id", c["primitiveId"],
                            "--designator", pl["designator"],
                            "--window", a.window], timeout=120)
                if ok and '"ok": true' in o:
                    n += 1
            out("  rename: %d 个" % n)
            if not save(a.window):
                out("  !! rename 后 save 失败")
                return 4
            # 只有全部对上才标完成
            parts2 = read_parts(a.window)
            if parts2 is not None:
                have = {c["designator"] for c in parts2}
                miss = [p["designator"] for p in placements
                        if p["designator"] not in have]
                if not miss:
                    S["renamed"] = True
                    jsave(st, S)
                    out("  rename: 校验通过（0 缺失）")
                else:
                    out("  rename: 仍有 %d 个未对上，下轮重试" % len(miss))

    # ---------- connect（分批 + 每批 save）----------
    if a.stage in ("all", "connect"):
        allc = []
        for pl in placements:
            for p in pl.get("pins") or []:
                net = p.get("net") or ""
                if net:
                    allc.append({"pin": "%s:%s" % (pl["designator"], p["number"]),
                                 "kind": "net_port_bi", "net": net})
        # 必须以**实际读回**为准：conn_done 记的是"提交成功"，
        # 但 autoconnect 返回 succeeded 后若 save 失败/connector 死亡，
        # 连接并未真正落盘。用 live 状态重建 todo 才可靠。
        parts0 = read_parts(a.window)
        live = {}
        if parts0 is not None:
            for c in parts0:
                for p in c.get("pins") or []:
                    if p.get("net"):
                        live["%s:%s" % (c["designator"], p["pinNumber"])] = p["net"]
        # 计划位号 -> 宿主实际位号（按坐标）
        bypos0 = {}
        if parts0 is not None:
            for c in parts0:
                if c.get("x") is not None and c.get("y") is not None:
                    bypos0[(int(c["x"]), int(c["y"]))] = c["designator"]
        mapped = []
        for pl in placements:
            h = bypos0.get((int(pl["x"]), int(pl["y"])))
            if not h:
                continue
            for p in pl.get("pins") or []:
                net = p.get("net") or ""
                # NC_<conn>_<pin> 是未用脚的占位网（gen_v3_netlists 生成），
                # 只挂连接器一个脚，不是真实信号，不连（连了反而形成单脚网告警）。
                if not net or net.startswith("NC_"):
                    continue
                mapped.append({"pin": "%s:%s" % (h, p["number"]),
                               "kind": "net_port_bi", "net": net})
        if parts0 is None:
            out("  !! 读回失败，无法重建 todo")
            return 4
        allc = mapped
        todo = [c for c in allc if live.get(c["pin"]) != c["net"]]
        done = set()
        out("  connect: 总 %d，已提交 %d，待做 %d"
            % (len(allc), len(done), len(todo)))
        nbatch = 0
        for i in range(0, len(todo), a.batch):
            if not alive(a.window):
                out("  !! connector 死亡，connect 中断（已 %d 批）" % nbatch)
                jsave(st, S)
                return 4
            chunk = todo[i:i + a.batch]
            cp = jpath(a.board, a.page_index, "c%d" % (i // a.batch))
            jsave(cp, {"connections": chunk, "rules": {}})
            ok, o = sh(["easyeda", "sch", "autoconnect", "--spec", cp,
                        "--replace", "--json", "--window", a.window],
                       timeout=420)
            d = as_json(o)
            n_ok = 0
            if d:
                n_ok = len(d.get("succeeded") or [])
                for pin in d.get("succeeded") or []:
                    done.add(pin)
                S["conn_done"] = sorted(done)
                jsave(st, S)
            out("    batch %d: %d/%d ok" % (i // a.batch, n_ok, len(chunk)))
            nbatch += 1
            # 每批立刻 save —— 这是抗 connector 死亡的关键
            if not save(a.window):
                out("    !! save 失败，停止")
                jsave(st, S)
                return 4

        # 兜底：批量 pass 之后仍失败的，逐条重试并变换 offset。
        # A4 上标记空间紧张，同一 offset 反复失败；换 offset 能把标记
        # 甩到空白区（实测：连接器 18 个顽固脚，变 offset 后 17/18 成功）。
        parts1 = read_parts(a.window)
        if parts1 is None:
            out("  !! 兜底读回失败")
            return 4
        live1 = {}
        for c in parts1:
            for p in c.get("pins") or []:
                if p.get("net"):
                    live1["%s:%s" % (c["designator"], p["pinNumber"])] = p["net"]
        stuck = [c for c in allc if live1.get(c["pin"]) != c["net"]]
        if stuck:
            out("  兜底：%d 条顽固连接，逐条试变 offset" % len(stuck))
            fixed = 0
            for idx, c in enumerate(stuck):
                if not alive(a.window):
                    out("    !! connector 死亡，兜底中断（已补 %d）" % fixed)
                    jsave(st, S)
                    return 4
                for off in (200, 260, 320, 140, 90, 60):
                    ok2, o2 = sh(["easyeda", "sch", "connect",
                                  "--pin", c["pin"], "--kind", "net_port_out",
                                  "--net", c["net"], "--offset", str(off),
                                  "--window", a.window], timeout=90)
                    if ok2 and '"ok": true' in o2:
                        fixed += 1
                        break
            out("  兜底：补上 %d / %d" % (fixed, len(stuck)))
            if not save(a.window):
                out("    !! 兜底后 save 失败")
                return 4

    # ---------- verify ----------
    if a.stage in ("all", "verify"):
        parts = read_parts(a.window)
        if parts is None:
            out("  !! 校验读回失败")
            return 4
        have = {}
        for c in parts:
            for p in c.get("pins") or []:
                if p.get("net"):
                    have["%s:%s" % (c["designator"], p["pinNumber"])] = p["net"]
        want = {}
        for pl in placements:
            for p in pl.get("pins") or []:
                net = p.get("net") or ""
                if net and not net.startswith("NC_"):
                    want["%s:%s" % (pl["designator"], p["number"])] = net
        good = sum(1 for k, v in want.items() if have.get(k) == v)
        des_ok = sum(1 for pl in placements
                     if any(c.get("designator") == pl["designator"
                                                          ] for c in parts))
        out("  校验: 连接 %d/%d 对上；器件 %d/%d 位号正确"
            % (good, len(want), des_ok, len(placements)))
        S["verify"] = {"conn_good": good, "conn_want": len(want),
                       "des_ok": des_ok, "des_want": len(placements)}
        jsave(st, S)
        return 0 if (good == len(want) and des_ok == len(placements)) else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
