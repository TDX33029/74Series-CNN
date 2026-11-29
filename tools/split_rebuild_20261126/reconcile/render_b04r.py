#!/usr/bin/env python3
"""B04R 单 64p 连接器原理图渲染器（方案一）。

与旧 render_group.py 的区别：
  * 每板只有 1 个 64p 连接器（J1），不是 4 个 30p×2；
  * 每板所有跨板网都上 J1 的 pin11-64，pin1-10 为电源；
  * 网络标签逐脚贴（K6：一次一个，5 次重试）；
  * clear 多轮直到 0（K20）；批量 create 前 lib_Device.get 预检（K15）；
  * 网表导出后落盘，供主控独立验收。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
BUILD = os.path.join(AUTH, "B04R_build.json")
CONNMAP = os.path.join(AUTH, "B04R_connmap.json")
PROJ = os.path.join(AUTH, "split_projects.json")

CONN_DEV = "3e4ee5c25edc40398db21a166f54374a"
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
BLOCK_W, BLOCK_H, PER_ROW, GAP_X, GAP_Y = 300, 220, 8, 20, 20
CONN_X = 3600


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def js(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def pwr_kind(nm):
    return "Ground" if "GND" in nm else "Power"


def pwr_net(nm):
    return "GND" if nm.endswith("::GND") else nm


class Drafter:
    def __init__(self, board_no):
        self.bno = board_no
        self.build = load(BUILD)
        self.connmap = load(CONNMAP)
        self.sp = load(PROJ)
        self.bd = self.build["boards"][board_no - 1]
        self.pm = self.connmap["boards"][board_no - 1]["pinmap"]
        recs = self.sp["B04R_CONV1"].get("boards") or {}
        key = "B04R_CONV1-%d" % board_no
        if key not in recs or not recs[key].get("pg"):
            raise SystemExit("board %s not created yet (%s)" % (board_no, key))
        self.pg = recs[key]["pg"]
        self.page = None
        self.comp = {}

    def layout(self):
        front = sorted(self.bd["front"],
                       key=lambda x: (0 if x["kind"] == "IC" else 1, x["ref"])
        )
        blocks = []
        for i, f in enumerate(front):
            r, c = divmod(i, PER_ROW)
            blocks.append({"ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
                           "x": 200 + c * (BLOCK_W + GAP_X),
                           "y": 200 + r * (BLOCK_H + GAP_Y)})
        byref = {b["ref"]: b for b in blocks}
        backs = []
        y0 = 200 + math.ceil(len(front) / PER_ROW) * (BLOCK_H + GAP_Y) + 160
        for i, f in enumerate(self.bd["back"]):
            r, c = divmod(i, PER_ROW)
            # 背面件不贴着 LED 摆：贴太近会让 30 单位标签桩互相压住 → 短路。
            # 原理图只负责连通性，位置与 PCB 无关，统一网格排开。
            x = 200 + c * (BLOCK_W + GAP_X)
            y = y0 + r * (BLOCK_H + GAP_Y)
            backs.append({"ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
                          "x": x, "y": y, "anchor": f.get("anchor_led")})
        conn = {"J1": {"x": CONN_X, "y": 200}}
        return {"blocks": blocks, "backs": backs, "conn": conn}

    def open_page(self):
        # V4.1.105 的 dmt_EditorControl.openDocument 缺失（K19），且对已激活页
        # 调用会挂住。改为由外部 `easyeda doc switch` 保证前台页，这里只记录。
        if os.environ.get("EDA_SKIP_OPEN") == "1":
            self.page = self.pg
            log("  图页（外部已切）%s" % self.pg)
            return
        r = br.ex("""
        var pg = %s;
        await eda.dmt_EditorControl.openDocument(pg);
        try{ await eda.dmt_EditorControl.waitForDocumentReady(pg); }catch(e){}
        return {page: pg};
        """ % js(self.pg), timeout=180)
        if not r or not r.get("page"):
            raise RuntimeError("open page failed %s" % r)
        self.page = r["page"]
        log("  图页 %s" % self.pg)

    def clear(self):
        # 大批量 delete 会把宿主挂死（6321 个属性一次删 20 分钟不返回）。
        # 改成小批 200，删一类查一次剩余，直到 0。
        def wipe(name, getter, deleter, chunk=200):
            total = 0
            for i in range(40):
                code = ("""
                var ids = await %s;
                if(!ids || !ids.length) return {n:0};
                var part = ids.slice(0,%d);
                await %s(part);
                var left = await %s;
                return {n:(left||[]).length};
                """ % (getter, chunk, deleter, getter))
                r = br.ex(code, timeout=180) or {}
                n = int(r.get("n", -1))
                if n < 0:
                    raise RuntimeError("%s 清理失败 %s" % (name, r))
                total += min(n, chunk)
                if n == 0:
                    return total
            raise RuntimeError("%s 清理不掉" % name)

        total_w = wipe("导线", "eda.sch_PrimitiveWire.getAllPrimitiveId()",
                       "eda.sch_PrimitiveWire.delete")
        total_c = wipe("器件", "eda.sch_PrimitiveComponent.getAllPrimitiveId()",
                       "eda.sch_PrimitiveComponent.delete")
        total_a = wipe("属性", "eda.sch_PrimitiveAttribute.getAllPrimitiveId()",
                       "eda.sch_PrimitiveAttribute.delete")
        log("  清空: 导线%d 器件%d 属性%d" % (total_w, total_c, total_a))

    def precheck(self):
        items = []
        seen = set()
        for p in self.lay["blocks"] + self.lay["backs"]:
            key = p["ref"]
            if key in seen:
                continue
            seen.add(key)
            src = next(x for x in self.bd["front"] + self.bd["back"] if x["ref"] == key)
            items.append({"lib": src["lib"], "uu": src["lib_uuid"], "ref": key})
        bad = []
        for i in range(0, len(items), 12):
            part = items[i:i + 12]
            r = br.ex("""
            var lst=%s, bad=[];
            for(var i=0;i<lst.length;i++){
              try{ var d=await eda.lib_Device.get(lst[i].uu); if(!d) bad.push([lst[i].uu,'null']); }
              catch(e){ bad.push([lst[i].uu,String(e)]); }
            }
            return {bad:bad};
            """ % js(part), timeout=300) or {}
            bad += r.get("bad") or []
        if bad:
            raise RuntimeError("坏库器件: %s" % bad)
        log("  库预检 %d 件 全部可读" % len(items))

    def place_parts(self, parts):
        ok = 0
        for b in parts:
            src = next(x for x in self.bd["front"] + self.bd["back"] if x["ref"] == b["ref"])
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
            if(!c) return {err:'null'};
            var a = c.toAsync();
            a.setState_Designator(%s);
            await a.done();
            return {id:c.getState_PrimitiveId()};
            """ % (js(src["lib"]), js(src["lib_uuid"]),
                   int(b["x"]), int(b["y"]), js(b["ref"])), timeout=180)
            if r and r.get("id"):
                self.comp[b["ref"]] = r["id"]
                ok += 1
            else:
                log("    !! 放件失败 %s: %s" % (b["ref"], r))
        log("  放件 %d/%d" % (ok, len(parts)))
        return ok

    def rescan(self):
        r = br.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var out = [];
        for(var id of (ids||[])){
          try{
            var c = await eda.sch_PrimitiveComponent.get(id);
            if(!c) continue;
            var t = c.getState_ComponentType && c.getState_ComponentType();
            if(t === 'netport' || t === 'netflag') continue;
            out.push({id:id, d:c.getState_Designator && c.getState_Designator()});
          }catch(e){}
        }
        return out;
        """, timeout=300)
        self.comp = {x["d"]: x["id"] for x in (r or []) if x.get("d")}
        log("  读回器件 %d" % len(self.comp))

    def stick(self, x, y, nm):
        if ispwr(nm):
            code = ("try{ await eda.sch_PrimitiveComponent.createNetFlag(%s,%s,%d,%d);"
                    " return {ok:1}; } catch(e){ return {ok:0,e:String(e)}; }"
                    % (js(pwr_kind(nm)), js(pwr_net(nm)), int(round(x)), int(round(y))))
        else:
            code = ("try{ await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);"
                    " return {ok:1}; } catch(e){ return {ok:0,e:String(e)}; }"
                    % (int(round(x)), int(round(y)), js(nm)))
        last = None
        for attempt in range(5):
            try:
                last = br.ex(code, timeout=120)
            except Exception as e:
                last = {"ok": 0, "e": str(e)[:80]}
            if (last or {}).get("ok"):
                return last
            try:
                br.ex("try{await eda.sch_Document.save();}catch(e){}return 1;", timeout=120)
            except Exception:
                pass
            time.sleep(1.2 * (attempt + 1))
        return last or {"ok": 0, "e": "retry exhausted"}

    def label_pins(self):
        net_of = {}
        for nm, mem in self.bd["nets"].items():
            for ref, pin in mem:
                net_of[(ref, str(pin))] = nm
        total = fail = 0
        for p in self.lay["blocks"] + self.lay["backs"]:
            pid = self.comp.get(p["ref"])
            if not pid:
                fail += 1
                continue
            r = br.ex("""
            var c=await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'nf'};
            var ps=await c.getAllPins();
            if(!ps) return {err:'np'};
            return {pins:ps.map(function(x){return {n:String(x.getState_PinNumber()),
                     x:x.getState_X(), y:x.getState_Y()};})};
            """ % js(pid), timeout=180)
            for q in (r or {}).get("pins") or []:
                nm = net_of.get((p["ref"], q["n"]))
                if not nm:
                    continue
                res = self.stick(q["x"], q["y"], nm)
                if (res or {}).get("ok"):
                    total += 1
                else:
                    fail += 1
                    log("    !! 标签失败 %s.%s %s %s" % (p["ref"], q["n"], nm, res))
        log("  引脚标签 %d（失败 %d）" % (total, fail))
        return total, fail

    def place_conn(self):
        r = br.ex("""
        var c = await eda.sch_PrimitiveComponent.create(
          {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
        if(!c) return {err:'null'};
        var a = c.toAsync();
        a.setState_Designator('J1');
        await a.done();
        return {id:c.getState_PrimitiveId()};
        """ % (js(CONN_LIB), js(CONN_DEV), CONN_X, 200), timeout=180)
        if not r or not r.get("id"):
            raise RuntimeError("J1 create failed %s" % r)
        self.comp["J1"] = r["id"]
        log("  连接器 J1 已放")

    def label_conn(self):
        pid = self.comp.get("J1")
        if not pid:
            r = br.ex("""
            var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out=null;
            for(var id of (ids||[])){ try{ var c=await eda.sch_PrimitiveComponent.get(id);
              if(c && c.getState_Designator && c.getState_Designator()==='J1') out=id; }catch(e){} }
            return out;
            """, timeout=180)
            pid = r
        if not pid:
            raise RuntimeError("J1 not found")
        r = br.ex("""
        var c=await eda.sch_PrimitiveComponent.get(%s);
        if(!c) return {err:'nf'};
        var ps=await c.getAllPins();
        return {pins:ps.map(function(x){return {n:String(x.getState_PinNumber()),
                 x:x.getState_X(), y:x.getState_Y()};})};
        """ % js(pid), timeout=180)
        total = fail = 0
        for q in (r or {}).get("pins") or []:
            nm = self.pm.get(q["n"])
            if not nm:
                continue
            res = self.stick(q["x"], q["y"], nm)
            if (res or {}).get("ok"):
                total += 1
            else:
                fail += 1
                log("    !! J1.%s %s %s" % (q["n"], nm, res))
        log("  J1 标签 %d（失败 %d）" % (total, fail))
        return total, fail

    def save(self):
        r = br.ex("try{var ok=await eda.sch_Document.save();return {ok:ok};}"
                  "catch(e){return {ok:0,e:String(e)};}", timeout=180)
        log("  保存: %s" % r)

    def netlist(self):
        r = br.ex("""
        var f=await eda.sch_ManufactureData.getNetlistFile("v","Protel2");
        if(!f) return {err:'null'};
        return {name:f.name, size:f.size, text:await f.text()};
        """, timeout=300)
        if not r or not r.get("text"):
            raise RuntimeError("netlist failed %s" % r)
        p = os.path.join(AUTH, "netlist_B04R_b%d.net" % self.bno)
        open(p, "w", encoding="utf-8", newline="\n").write(r["text"])
        log("  网表 %d 字节 -> %s" % (r["size"], p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--stage", default="all",
                    choices=["all", "parts", "labels", "conn", "netlist"])
    a = ap.parse_args()
    D = Drafter(a.board)
    D.lay = D.layout()
    log("=" * 88)
    log("B04R 板 %d  正面%d 背面%d 外部网%d"
        % (a.board, len(D.lay["blocks"]), len(D.lay["backs"]),
           len(D.bd["external"])))
    log("=" * 88)
    D.open_page()
    if a.stage in ("labels", "conn", "netlist"):
        D.rescan()
    if a.stage in ("all", "parts"):
        D.clear()
        D.precheck()
        D.place_parts(D.lay["blocks"] + D.lay["backs"])
        D.rescan()
        exp = len(D.lay["blocks"]) + len(D.lay["backs"])
        if "J1" in D.comp:
            exp += 1
        log("  器件数核对: 读回 %d / 期望 %d" % (len(D.comp), exp))
        if len(D.comp) != exp:
            raise RuntimeError("器件数不符，停止")
    if a.stage in ("all", "labels"):
        D.label_pins()
    if a.stage in ("all", "conn"):
        D.place_conn()
        D.label_conn()
    if a.stage in ("all", "netlist"):
        D.netlist()
    D.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
