#!/usr/bin/env python3
"""按 V3 composition 把一块板落地到指定原理图页（CLI 逐条 + 重试 + 断点续跑）。

为什么不用 `sch apply` playbook：
  playbook 的 `schematic.component.place` 不接受 designator（解析时被静默丢弃），
  宿主会把 U9135 改成 U1、LED_DATA2 改成 LED_DATA1，后续 `REF:PIN` 全部失配。
  而 `sch place --designator` 一次调用就能原子设定位号（实测 23/23 成功）。
  同理 `sch connect --pin REF:PIN` 由 CLI 解析成坐标，比 playbook 里
  `connect_pin` 需要 pinX/pinY 更可靠。

为什么需要替代器件表：
  4 个库器件在 create 时必然令宿主写路径 wedge（各复现 3-5 次，跨 3 次 EDA 重启）：
    CD74HC74E / Res_0402 / S8050 / SN74HC86N
  占全部 place 的 42.7%（1191/2789）。替代品见 v3_device_substitutes.json。

可靠性设计：
  * 进度写 journal（jsonl，逐条 flush）—— 崩溃后 --resume 跳过已完成
  * 每条命令失败先做健康探测，队列未排空就等，排空后再重试（最多 N 次）
  * 探测用 `project info`（轻量），不用 pages.list（会枚举 185 页压断 connector）

用法：
  python -I -m reconcile.apply_board --board B08-5_FC1-2 --window <win>
  python -I -m reconcile.apply_board --board B08-5_FC1-2 --window <win> --resume
  python -I -m reconcile.apply_board --board B08-5_FC1-2 --window <win> --stage place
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
SRC = os.path.join(ROOT, "v3_compositions_full")
SUBS = os.path.join(ROOT, "v3_device_substitutes.json")
NETDIR = os.path.join(ROOT, "split_netlists_v3")
JOURNAL_DIR = os.path.join(ROOT, ".work", "apply_journal")
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
CONN_FP = "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"
CONN_DEV = "0b58c6d6f14741e481378bf157344802"


def sh(args, timeout=120):
    """跑一条 easyeda 命令，返回 (ok, 合并输出)。"""
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    try:
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "LOCAL_TIMEOUT"
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def queued_ok(window, wait_s=90):
    """等宿主动作队列排空（轻量读 project info）。"""
    t0 = time.time()
    while time.time() - t0 < wait_s:
        ok, out = sh(["easyeda", "project", "info", "--window", window], timeout=40)
        if ok and '"ok": true' in out:
            return True
        time.sleep(5)
    return False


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


def resolve_devices(board):
    """给每个 designator 定出 (libraryUuid, deviceUuid)，坏器件已替换。"""
    ident = json.load(open(os.path.join(ROOT, "v3_device_identity.json"),
                           encoding="utf-8"))
    sub = json.load(open(SUBS, encoding="utf-8"))["substitutes"]
    ref2pf = netlist_parttypes(board)
    doc = json.load(open(os.path.join(SRC, board + ".json"), encoding="utf-8"))
    mm = doc["modules"][0]

    out = []
    for pl in mm["placements"]:
        ref = pl["designator"]
        pt, pf = ref2pf.get(ref, ("", ""))
        if not pf:
            pf = (pl.get("footprintRef") or {}).get("name") or ""
        if ref.startswith("J_") or pf == CONN_FP:
            out.append((ref, CONN_LIB, CONN_DEV, pl))
            continue
        hit = ident.get("%s|%s" % (pt, pf))
        if not hit:
            cands = [v for k, v in ident.items() if k.endswith("|" + pf)]
            if len({c["deviceUuid"] for c in cands}) == 1:
                hit = cands[0]
        if not hit:
            out.append((ref, None, None, pl))
            continue
        du, lu = hit["deviceUuid"], hit["libraryUuid"]
        if du in sub:
            s = sub[du]
            du, lu = s["uuid"], hit["libraryUuid"]
        out.append((ref, lu, du, pl))
    return out


def load_journal(path):
    done = set()
    if not os.path.isfile(path):
        return done
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") == "ok":
            done.add(r.get("id"))
    return done


def append_journal(path, rec):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def run_step(args, label, window, journal, step_id, retries=6):
    """执行一条命令，带队列探测与重试。"""
    for attempt in range(1, retries + 1):
        ok, out = sh(args, timeout=120)
        if ok and '"ok": true' in out:
            append_journal(journal, {"id": step_id, "status": "ok",
                                     "attempt": attempt})
            return True
        low = out.lower()
        stalled = ("did not respond" in low or "deadline exceeded" in low
                   or "LOCAL_TIMEOUT" in out or "stalled" in low
                   or "queue blocked" in low)
        append_journal(journal, {"id": step_id, "status": "retry",
                                 "attempt": attempt,
                                 "reason": out[-300:]})
        if stalled:
            # 宿主队列被上一条卡住：先等它排空，不要立刻重发
            if not queued_ok(window, wait_s=60):
                print("    !! %s 第%d次: 队列 %ds 未排空" % (label, attempt, 60))
            else:
                time.sleep(2)
        else:
            time.sleep(3)
    append_journal(journal, {"id": step_id, "status": "fail"})
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--window", required=True)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--stage", default="all", choices=["all", "place", "connect"])
    ap.add_argument("--offset", type=float, default=25.0,
                    help="connect 引线长度（避开 10 的倍数）")
    a = ap.parse_args()

    os.makedirs(JOURNAL_DIR, exist_ok=True)
    journal = os.path.join(JOURNAL_DIR, a.board + ".jsonl")
    done = load_journal(journal) if a.resume else set()

    devs = resolve_devices(a.board)
    missing = [ref for ref, lu, du, _ in devs if not du]
    if missing:
        print("!! 无法解析器件身份: %s" % ", ".join(missing))
        return 2

    stats = {"place_ok": 0, "place_skip": 0, "place_fail": 0,
             "conn_ok": 0, "conn_skip": 0, "conn_fail": 0}
    failed = []

    if a.stage in ("all", "place"):
        print("=== place %d 器件 ===" % len(devs))
        for ref, lu, du, pl in devs:
            sid = "place-%s" % ref
            if sid in done:
                stats["place_skip"] += 1
                continue
            args = ["easyeda", "sch", "place",
                    "--lib", lu, "--uuid", du,
                    "--x", str(int(pl["x"])), "--y", str(int(pl["y"])),
                    "--rotation", str(int(pl.get("rotation") or 0)),
                    "--designator", ref, "--window", a.window]
            if run_step(args, ref, a.window, journal, sid):
                stats["place_ok"] += 1
                print("  ok   %s" % ref)
            else:
                stats["place_fail"] += 1
                failed.append(ref)
                print("  FAIL %s" % ref)

    if a.stage in ("all", "connect"):
        pins = [(pl["designator"], p) for _, _, _, pl in devs
                for p in (pl.get("pins") or []) if p.get("net")]
        print("=== connect %d 引脚 ===" % len(pins))
        for ref, p in pins:
            sid = "conn-%s-%s" % (ref, p["number"])
            if sid in done:
                stats["conn_skip"] += 1
                continue
            net = p["net"]
            args = ["easyeda", "sch", "connect",
                    "--pin", "%s:%s" % (ref, p["number"]),
                    "--kind", "net_label", "--net", net,
                    "--offset", str(a.offset), "--window", a.window]
            if run_step(args, sid, a.window, journal, sid):
                stats["conn_ok"] += 1
            else:
                stats["conn_fail"] += 1
                failed.append(sid)

    print("\n" + "=" * 56)
    print(json.dumps(stats, ensure_ascii=False))
    if failed:
        print("失败 %d 项，前 10: %s" % (len(failed), ", ".join(failed[:10])))
        print("可 --resume 续跑")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
