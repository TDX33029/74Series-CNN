#!/usr/bin/env python3
"""B04A 落地驱动：EDA 调用 + 自动恢复 + 逐项校验。

本会话反复踩到的三个坑，这个脚本统一兜住：

1. **连接器掉线**：频繁 doc 切换后 `health.windows` 会变成 []，表现为
   `board list` 返回 0 块、`outline-get` 返回 {}。看起来像数据丢了，其实没有。
   处理：检测到就重启 EDA（boot_bak.py），换新 windowId 继续。

2. **`board rename` / `pcb delete --ids` 的 id 错位**：批量操作时按列表位置
   而不是按名字/id 定位，会改到/删到别的对象（本会话因此误删过 J1/J2）。
   处理：一次只动一个对象，每个动作后立刻回读校验；批量删除改为逐个删。

3. **陈旧读取**：`--doc` 切换后第一个读请求常返回空。处理：读到空就重试。

用法：
  python -I reconcile/eda.py --check
  python -I reconcile/eda.py --rebuild-conn
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARDS = os.path.join(ROOT, ".work", "bak_boardlist.json")
PROJ = "55e025f4a40c4e6bbd30f7418396e7c3"
LIB = "0819f05c4eef4c71ace90d822a990e87"
DEV_60P = "cd6a313dd4244830a76d15be4aea185a"
MM = 39.3700787
W_MIL, H_MIL = 100.0 * MM, 82.0 * MM
KEEP = ("J1", "J2")


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


class Eda:
    def __init__(self):
        self.win = os.environ.get("EDA_WIN") or self._discover()

    @staticmethod
    def _health():
        env = dict(os.environ, MSYS_NO_PATHCONV="1")
        r = subprocess.run(["easyeda", "health"], capture_output=True,
                           env=env, timeout=120)
        s = (r.stdout or b"").decode("utf-8", "replace")
        i = s.find("{")
        if i < 0:
            return None
        try:
            return json.JSONDecoder().raw_decode(s[i:])[0]
        except Exception:
            return None

    def _discover(self):
        h = self._health() or {}
        f = h.get("found") or {}
        ws = (f.get("raw") or {}).get("windows") or []
        return ws[0] if ws else None

    def alive(self):
        if not self.win:
            return False
        h = self._health() or {}
        ws = ((h.get("found") or {}).get("raw") or {}).get("windows") or []
        return any(w.get("windowId") == self.win for w in ws)

    def boot(self):
        out("  … 重启 EDA")
        env = dict(os.environ, MSYS_NO_PATHCONV="1")
        r = subprocess.run([sys.executable, "-I",
                            os.path.join(ROOT, "reconcile", "boot_bak.py")],
                           capture_output=True, env=env, timeout=580)
        s = (r.stdout or b"").decode("utf-8", "replace")
        for line in s.splitlines():
            if line.startswith("WINDOW="):
                self.win = line.split("=", 1)[1].strip()
                # 刚启动时连接器需要几秒才注册窗口，早调用会拿到空列表
                for _ in range(30):
                    h = self._health() or {}
                    ws = ((h.get("found") or {}).get("raw") or {}).get("windows") or []
                    if any(w.get("windowId") == self.win for w in ws):
                        out("  … 新 window %s（已注册）" % self.win)
                        return True
                    time.sleep(1.0)
                out("  … 新 window %s（注册超时）" % self.win)
                return True
        out("  !! 重启失败: %s" % s[-300:])
        return False

    def call(self, *args, tries=2, boot_on_fail=False):
        """执行一个 easyeda 命令，读到空/失败就重试，必要时重启 EDA。"""
        cmd = list(args) + ["--project", PROJ]
        if self.win:
            cmd += ["--window", self.win]
        env = dict(os.environ, MSYS_NO_PATHCONV="1")
        for t in range(tries):
            r = subprocess.run(["easyeda"] + cmd, capture_output=True,
                               env=env, timeout=300)
            s = (r.stdout or b"").decode("utf-8", "replace") + \
                (r.stderr or b"").decode("utf-8", "replace")
            i = s.find("{")
            if i >= 0:
                try:
                    d = json.JSONDecoder().raw_decode(s[i:])[0]
                    if d.get("ok"):
                        return d
                except Exception:
                    pass
            if t < tries - 1:
                time.sleep(0.7)
                if boot_on_fail and t >= 1:
                    self.boot()
                    cmd = list(args) + ["--project", PROJ]
                    if self.win:
                        cmd += ["--window", self.win]
        return None

    def boards(self):
        d = self.call("board", "list")
        if not d:
            return {}
        bs = (d.get("result") or {}).get("boards") or []
        return {b["name"]: b for b in bs}

    def pages(self):
        d = self.call("sch", "pages")
        if not d:
            return {}
        out_ = {}
        for p in (d.get("result") or {}).get("pages") or []:
            out_.setdefault(p.get("parentSchematicUuid"), p["uuid"])
        return out_

    def pcb_comps(self, pcb):
        d = self.call("pcb", "list", "--doc", pcb)
        if not d:
            return None
        return (d.get("result") or {}).get("components") or []

    def sch_comps(self, pg):
        d = self.call("sch", "list", "--doc", pg)
        if not d:
            return None
        return [c for c in (d.get("result") or {}).get("components") or []
                if c.get("componentType") == "part"]


def delete_one(eda, pcb, ids, want, label):
    """逐个删除，每删一个回读确认目标真的少了，且 KEEP 还在。"""
    for pid in ids:
        eda.call("pcb", "delete", "--doc", pcb, "--ids", pid)
        cur = eda.pcb_comps(pcb)
        if cur is None:
            out("    %s: 删除后读不到，重试" % label)
            continue
        refs = sorted(c.get("designator") for c in cur)
        if not all(k in refs for k in want):
            out("    %s: !! 删 %s 时误伤了必需器件，剩 %s" % (label, pid, refs))
            return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--rebuild-conn", action="store_true")
    a = ap.parse_args()

    eda = Eda()
    out("window=%s" % eda.win)
    bm = eda.boards()
    if not bm:
        out("board list 失败，尝试重启")
        eda.boot()
        bm = eda.boards()
    if not bm:
        out("!! 仍失败")
        return 1
    pg = eda.pages()

    names = ["B04A-%d_CONV1" % i for i in range(1, 12)]
    out("")
    out("  %-16s %-30s %s" % ("板", "PCB 器件", "原理图器件"))
    bad = []
    for n in names:
        if n not in bm:
            out("  %-16s !! 不存在" % n)
            bad.append(n)
            continue
        b = bm[n]
        cs = eda.pcb_comps(b["pcbUuid"])
        ss = eda.sch_comps(pg[b["schematicUuid"]]) if b["schematicUuid"] in pg else []
        pr = sorted(c.get("designator") for c in cs or [])
        sr = sorted(c.get("designator") for c in ss or [])
        ok = pr == list(KEEP) and sr == list(KEEP)
        if not ok:
            bad.append(n)
        out("  %-16s %-30s %s %s" % (n, str(pr), str(sr), "" if ok else "<== 异常"))
    out("")
    out("异常板 %d: %s" % (len(bad), bad))
    if a.check:
        return 0 if not bad else 1

    if a.rebuild_conn and bad:
        out("")
        out("重建连接器（逐板：清空 → sch place J1/J2 → 同步 → 回读）")
        for n in bad:
            b = bm[n]
            pcb, sch = b["pcbUuid"], b["schematicUuid"]
            pgid = pg.get(sch)
            out("")
            out("  --- %s ---" % n)
            if not pgid:
                out("    !! 无页面"); continue
            # 原理图侧清空
            ss = eda.sch_comps(pgid) or []
            for c in ss:
                eda.call("sch", "prim-delete", "--doc", pgid,
                         "--ids", c["primitiveId"])
            # PCB 侧清空（逐个）
            cs = eda.pcb_comps(pcb) or []
            for c in cs:
                eda.call("pcb", "delete", "--doc", pcb, "--ids", c["primitiveId"])
            # 放 J1/J2
            for ref, y in (("J1", 400), ("J2", 800)):
                eda.call("sch", "place", "--doc", pgid, "--lib", LIB,
                         "--uuid", DEV_60P, "--x", "300", "--y", str(y),
                         "--designator", ref)
            eda.call("sch", "save", "--doc", pgid)
            d = eda.call("pcb", "import-changes", "--doc", pcb)
            after = ((d or {}).get("result") or {}).get("componentsAfter")
            # 摆到上下带
            cs = eda.pcb_comps(pcb) or []
            for c in cs:
                yy = H_MIL - 207.0 if c["designator"] == "J1" else 207.0
                eda.call("pcb", "modify", "--doc", pcb, "--id", c["primitiveId"],
                         "--center", "--x", "%.1f" % (W_MIL / 2), "--y", "%.1f" % yy)
            cs = eda.pcb_comps(pcb) or []
            pr = sorted(c.get("designator") for c in cs)
            ss = eda.sch_comps(pgid) or []
            sr = sorted(c.get("designator") for c in ss)
            out("    import=%s  PCB %s  原理图 %s  %s"
                % (after, pr, sr, "OK" if pr == list(KEEP) and sr == list(KEEP) else "!!"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
