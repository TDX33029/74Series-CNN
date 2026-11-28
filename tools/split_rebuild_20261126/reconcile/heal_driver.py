#!/usr/bin/env python3
"""自愈驱动：反复调用 land_board.py，connector 死掉就自动重启 EDA 并续跑。

为什么需要它：
  本工程（188 页 / 92 PCB）的 connector 在密集写操作后必然死亡，
  且不能自愈：`no connector registered for window ...`。
  唯一恢复手段是重启 lceda-pro 再打开工程。

它做四件事（全部实测有效）：
  1. 杀 lceda-pro -> 重写 window-state.json -> 启动 -> 等 50s
  2. `project open` 常返回 false 但其实已打开 —— 用 `project info` 的 ok 复核
  3. 工程刚打开时 `sch pages` 返回 [] 或报错 —— 轮询到 >150 页为止
  4. `doc open <page> --window <win>` 切页（不用 --doc，它内部走 pages.list）

用法：
  python -I -m reconcile.heal_driver --board B08-5_FC1-2 --page <uuid>
  python -I -m reconcile.heal_driver --board X --page <uuid> --max-rounds 8
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time


def gprint(s):
    """终端是 GBK，统一做安全编码。"""
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
PROJ = "86c1d8c59be2462ebb49fab075a5c297"
EXE = r"C:\Program Files\lceda-pro\lceda-pro.exe"
WSTATE = r"C:\Users\Lenovo\AppData\Local\LCEDA-Pro\window-state.json"
PS = "powershell"


def sh(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    try:
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def ps(cmd, timeout=180):
    return sh([PS, "-NoProfile", "-Command", cmd], timeout=timeout)


def window_id():
    ok, out = sh(["easyeda", "daemon", "health"], timeout=90)
    import re
    m = re.search(r'"windowId":\s*"([a-f0-9-]{36})"', out)
    return m.group(1) if m else None


def health_ok():
    ok, out = sh(["easyeda", "daemon", "health"], timeout=90)
    return "✓ connector" in out


def restart_eda():
    print("[heal] 重启 EDA ...")
    ps("Stop-Process -Name lceda-pro -Force -ErrorAction SilentlyContinue; "
       "Start-Sleep -Seconds 4", timeout=120)
    try:
        os.makedirs(os.path.dirname(WSTATE), exist_ok=True)
        json.dump({"bounds": {"x": 100, "y": 60, "width": 1600, "height": 950},
                   "maximized": False, "fullscreen": False},
                  open(WSTATE, "w"))
    except Exception as e:
        print("[heal] window-state 写入失败: %s" % e)
    subprocess.Popen([EXE], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True)
    for i in range(14):
        time.sleep(6)
        if health_ok():
            print("[heal] connector 已连上（%ds）" % ((i + 1) * 6))
            break
    else:
        print("[heal] !! connector 未连上")
        return None
    return window_id()


def open_project(win):
    print("[heal] 打开工程 ...")
    sh(["easyeda", "project", "open", "--project-uuid", PROJ,
        "--window", win, "--allow-discard-unsaved"], timeout=300)
    for i in range(12):
        time.sleep(5)
        ok, out = sh(["easyeda", "project", "info", "--window", win], timeout=90)
        if ok and '"ok": true' in out and "74CNN-BRD" in out:
            print("[heal] 工程已打开")
            return True
    return False


def wait_pages(min_pages=150, tries=14):
    import re
    for i in range(tries):
        time.sleep(10)
        ok, out = sh(["easyeda", "sch", "pages", "--project", "74CNN-BRD"],
                     timeout=180)
        n = 0
        m = re.search(r'"pages":\s*\[', out)
        if m:
            i2 = out.find("{")
            try:
                d = json.JSONDecoder().raw_decode(out[i2:])[0]
                n = len((d.get("result") or {}).get("pages") or [])
            except Exception:
                n = 0
        print("[heal] pages=%d (try %d)" % (n, i + 1))
        if n >= min_pages:
            return True
    return False


def open_page(win, page):
    ok, out = sh(["easyeda", "doc", "open", page, "--window", win], timeout=240)
    return ok and "opened" in out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--page", required=True)
    ap.add_argument("--max-rounds", type=int, default=10)
    ap.add_argument("--page-index", type=int, default=0)
    ap.add_argument("--stage", default="all",
                    choices=["all", "place", "rename", "connect", "verify"])
    ap.add_argument("--skip-restart", action="store_true")
    a = ap.parse_args()

    for rnd in range(1, a.max_rounds + 1):
        print("\n########## round %d ##########" % rnd)
        if not health_ok():
            if a.skip_restart:
                print("[heal] connector 不可用且 --skip-restart")
                return 1
            win = restart_eda()
            if not win:
                continue
            if not open_project(win):
                print("[heal] 工程打开失败，下一轮重试")
                continue
            wait_pages()
        else:
            win = window_id()
            if not win:
                continue
            # 工程可能没开
            ok, out = sh(["easyeda", "project", "info", "--window", win],
                         timeout=90)
            if not (ok and "74CNN-BRD" in out):
                open_project(win)
                wait_pages()

        open_page(win, a.page)
        print("[heal] win=%s page=%s" % (win, a.page))
        cmd = [sys.executable, "-I", "reconcile/single_session.py",
               "--board", a.board, "--page", a.page,
               "--window", win, "--page-index", str(a.page_index)]
        if a.stage:
            cmd += ["--stage", a.stage]
        ok, out = sh(cmd, timeout=1800)
        tail = (out or "")[-3000:]
        print(tail.encode("gbk", "replace").decode("gbk"))
        if ok:
            print("[heal] done")
            return 0
        # connect 阶段是「每次重启推进一批」：只要本轮有推进就继续，
        # 不因单批失败而退出（剩余连接每轮减少）。
        import re as _re
        m = _re.search("connect: .*? (\d+).*? (\d+)", out)
        if m:
            total, done = int(m.group(1)), int(m.group(2))
            print("[heal] progress %d/%d" % (done, total))
            if done >= total:
                print("[heal] connect done")
                return 0
            prev = getattr(main, "_prev", -1)
            main._prev = done
            if done == prev:
                print("[heal] no progress this round, stop")
                return 1
            continue
        if "connector" in out.lower() or "NO_CONNECTOR" in out:
            continue
        print("[heal] failed (non-connector), stop")
        return 1
    print("\n[heal] 达到最大轮数")
    return 1


if __name__ == "__main__":
    sys.exit(main())
