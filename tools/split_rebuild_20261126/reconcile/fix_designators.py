#!/usr/bin/env python3
"""修位号 —— 把 EDA 自动编号的位号改回 build 里的目标位号。

为什么需要（B05 板4 血教训）：
  render_group.py 批量放件时用
      var a = c.toAsync(); a.setState_Designator(ref); a.done();
  其中 `done()` **必须 await**。不 await 时后续 create 会先提交，
  前 7 件的 setState_Designator 被覆盖，EDA 给了 U1..U7 自动编号，
  于是网表里多出 7 个不属于本板的器件，accept_group.py 的 T4 直接 FAIL。

本脚本按坐标把「自动编号件」认回「目标位号」：
  1. 读 build 里本板的 front+back，得到 ref -> 目标位号
  2. 读 layout/ledmod 里的 ref -> (x,y)，这是渲染时用的坐标
  3. 在线读回每个 part 的 (designator, x, y)
  4. 对 designator 不在期望集合里的 part，按坐标匹配到 layout 里的 ref，
     再改成该 ref
  5. 改完回读校验，全部命中才退出 0

用法：
  python -I reconcile/fix_designators.py --group B05 --board 4 --page <uuid>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
PORTS = range(49620, 49630)


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


class Eda:
    def __init__(self, proj):
        self.proj = proj
        self.port = None
        for p in PORTS:
            try:
                d = json.load(urllib.request.urlopen(
                    "http://127.0.0.1:%d/health" % p, timeout=2))
                if d.get("service") == "easyeda-bridge":
                    self.port = p
                    break
            except Exception:
                pass
        if not self.port:
            raise SystemExit("桥未运行")
        self.win = None

    def find(self):
        d = json.load(urllib.request.urlopen(
            "http://127.0.0.1:%d/eda-windows" % self.port, timeout=5))
        for w in d.get("windows") or []:
            wid = w.get("windowId")
            try:
                req = urllib.request.Request(
                    "http://127.0.0.1:%d/execute" % self.port,
                    data=json.dumps({
                        "code": "var p=await eda.dmt_Project.getCurrentProjectInfo();"
                                "return p&&p.uuid;",
                        "windowId": wid}).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                r = json.load(urllib.request.urlopen(req, timeout=20))
                if r.get("success") and r.get("result") == self.proj:
                    return wid
            except Exception:
                pass
        return None

    def ex(self, code, timeout=300):
        if not self.win:
            self.win = self.find()
        if not self.win:
            raise RuntimeError("未找到工程窗口")
        req = urllib.request.Request(
            "http://127.0.0.1:%d/execute" % self.port,
            data=json.dumps({"code": code, "windowId": self.win}).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(req, timeout=timeout))
        if not d.get("success"):
            raise RuntimeError("EDA 调用失败: %s" % str(d.get("error") or d)[:300])
        return d.get("result")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--page", required=True)
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not g:
        raise SystemExit("未知组 %s" % a.group)
    build = load(os.path.join(AUTH, "%s_build.json" % g))
    bd = build["boards"][a.board - 1]
    want = {x["ref"] for x in bd["front"] + bd["back"]}

    lay = load(os.path.join(AUTH, "%s_layout_b%d.json" % (g, a.board)))
    lm = load(os.path.join(AUTH, "%s_ledmod_b%d.json" % (g, a.board)))
    pos = {}
    for p in lay["parts"] + lm["parts"]:
        pos[p["ref"]] = (int(p["x"]), int(p["y"]))

    eda = Eda(sp[g]["uuid"])
    eda.ex("await eda.dmt_EditorControl.openDocument(%s);return 1;"
           % json.dumps(a.page), timeout=180)

    def read():
        return eda.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var out = [];
        for(var id of (ids||[])){
          var o = await eda.sch_PrimitiveComponent.get(id);
          if(!o) continue;
          if((o.getState_ComponentType&&o.getState_ComponentType())!=='part') continue;
          out.push({id:id, d:o.getState_Designator&&o.getState_Designator(),
                    x:o.getState_X&&o.getState_X(), y:o.getState_Y&&o.getState_Y()});
        }
        return out;
        """, timeout=400)

    parts = read()
    log("在线 part %d，期望 %d" % (len(parts), len(want)))
    wrong = [p for p in parts if p["d"] not in want]
    log("位号不符 %d 件: %s" % (len(wrong),
                                [(p["d"], p["x"], p["y"]) for p in wrong[:12]]))
    if not wrong:
        log("无需修改")
        return 0

    # 已被正确占用的目标位号不能重复使用
    taken = {p["d"] for p in parts if p["d"] in want}
    plan = []
    for p in wrong:
        cand = None
        for ref, (x, y) in pos.items():
            if ref in taken:
                continue
            if abs(x - p["x"]) <= 1 and abs(y - p["y"]) <= 1:
                cand = ref
                break
        if cand:
            plan.append((p["id"], p["d"], cand))
            taken.add(cand)
        else:
            log("  !! %s @(%s,%s) 找不到对应目标位号"
                % (p["d"], p["x"], p["y"]))

    if plan:
        r = eda.ex("""
        var plan = %s, out = [];
        for(var i=0;i<plan.length;i++){
          var o = await eda.sch_PrimitiveComponent.get(plan[i][0]);
          if(!o){ out.push([plan[i][1],plan[i][2],'nf']); continue; }
          var t = o.toAsync();
          t.setState_Designator(plan[i][2]);
          await t.done();
          out.push([plan[i][1],plan[i][2],'ok']);
        }
        return out;
        """ % json.dumps([[i, o, n] for i, o, n in plan], separators=(",", ":")),
                    timeout=400)
        for x in (r or []):
            log("  %s -> %s  %s" % (x[0], x[1], x[2]))
        eda.ex("try{await eda.dmt_EditorControl.saveDocument();}catch(e){}return 1;",
               timeout=180)

    parts = read()
    bad = [p["d"] for p in parts if p["d"] not in want]
    dup = {}
    for p in parts:
        dup[p["d"]] = dup.get(p["d"], 0) + 1
    dups = {k: v for k, v in dup.items() if v > 1}
    miss = sorted(want - {p["d"] for p in parts})
    log("复核: 不符 %d，重复 %s，缺 %d %s"
        % (len(bad), dups or "无", len(miss), miss[:8]))
    return 0 if (not bad and not dups and not miss) else 1


if __name__ == "__main__":
    sys.exit(main())
