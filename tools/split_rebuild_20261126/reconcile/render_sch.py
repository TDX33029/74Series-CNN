#!/usr/bin/env python3
"""把 layout_bN.json 渲染进 EDA 原理图。

与之前的关键区别（都是照 user 的 Board6 LED 模块实测修正）：
  1. 器件带旋转（rot=90/270），以前全用 0
  2. 网格对齐 10，器件引脚才能相互咬合
  3. 网络标签直接用原始网名（734 个带 / 的保持原样），
     只有 B04-x::$$ 这类自动名换成 AUTO_xxx（357 个）
  4. 全用 NetLabel，不用 NetPort
  5. 电源用 NetFlag（Power/Ground）
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, ".work", "auth", "B04_build.json")
LAYOUT = os.path.join(ROOT, ".work", "auth", "layout_b%d.json")
PINMAP = os.path.join(ROOT, ".work", "auth", "conn_pinmap.json")
BOARDS = os.path.join(ROOT, ".work", "auth", "b04a_boards.json")
PLACE = os.path.join(ROOT, ".work", "auth", "place_ident.json")
ALIAS = os.path.join(ROOT, ".work", "auth", "net_alias.json")

CONN_DEV = "cd6a313dd4244830a76d15be4aea185a"
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
PWR_SET = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR_SET or nm.endswith("::GND")


def pwr_kind(nm):
    return "Ground" if nm in ("GND", "AGND", "DGND") else "Power"


def js(s):
    return json.dumps(s, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--page", default=None, help="override page uuid (for testing on a scratch board)")
    ap.add_argument("--stage", default="all",
                    choices=["all", "parts", "labels", "conns", "netlist", "clear"])
    a = ap.parse_args()

    bno = a.board
    build = json.load(open(BUILD, encoding="utf-8"))
    bd = build["boards"][bno - 1]
    lay = json.load(open(LAYOUT % bno, encoding="utf-8"))
    pinmap = json.load(open(PINMAP, encoding="utf-8"))["boards"][bno - 1]
    boards = json.load(open(BOARDS, encoding="utf-8"))
    place = json.load(open(PLACE, encoding="utf-8"))
    alias = json.load(open(ALIAS, encoding="utf-8"))

    binfo = boards["B04A-%d_CONV1" % bno]

    log("=" * 88)
    log("渲染原理图  板 %d" % bno)
    log("=" * 88)

    # 打开图纸
    if a.page:
        r = br.ex("""
        await eda.dmt_EditorControl.openDocument(%s);
        await eda.dmt_EditorControl.waitForDocumentReady(%s);
        return {page:%s, name:'scratch'};
        """ % (js(a.page), js(a.page), js(a.page)), timeout=180)
    else:
        r = br.ex("""
        var bs = await eda.dmt_Board.getAllBoardsInfo();
        var b = bs.find(function(x){return x.uuid === %s;});
        if(!b) return {err:'no board'};
        var pg = (b.schematic.page || [])[0];
        await eda.dmt_EditorControl.openDocument(pg.uuid);
        await eda.dmt_EditorControl.waitForDocumentReady(pg.uuid);
        return {page: pg.uuid, name: pg.name};
        """ % js(binfo["u"]), timeout=180)
    if not r or r.get("err"):
        raise RuntimeError("open failed %s" % r)
    log("  图纸 %s" % r["name"])

    if a.stage in ("all", "clear"):
        c = br.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var kill = [];
        for(var id of (ids||[])){
          var o = await eda.sch_PrimitiveComponent.get(id);
          if(!o) continue;
          var t = o.getState_ComponentType && o.getState_ComponentType();
          if(t === 'part' || t === 'netflag' || t === 'netport') kill.push(id);
        }
        if(kill.length) await eda.sch_PrimitiveComponent.delete(kill);
        return {removed:kill.length, left:(await eda.sch_PrimitiveComponent.getAllPrimitiveId()||[]).length};
        """, timeout=400)
        log("  清空旧器件 %d，剩 %d（图框保留）" % (c.get("removed", 0), c.get("left", 0)))
        if a.stage == "clear":
            return 0

    # ---------- 放件（带旋转） ----------
    comp = {}
    if a.stage in ("all", "parts"):
        ok = 0
        for p in lay["parts"]:
            pi = place.get("%s|%s" % (p["cname"], p["fp"])) or {}
            lib, dev = pi.get("lib"), pi.get("uuid")
            if not lib or not dev:
                log("    !! %s 缺库 %s|%s" % (p["ref"], p["cname"], p["fp"]))
                continue
            rr = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", %d, false, true, true);
            if(!c) return {err:'null'};
            var x = c.toAsync(); x.setState_Designator(%s); x.done();
            return {id:c.getState_PrimitiveId()};
            """ % (js(lib), js(dev), p["x"], p["y"], p.get("rot", 0), js(p["ref"])),
                timeout=180)
            if rr and rr.get("id"):
                comp[p["ref"]] = rr["id"]
                ok += 1
        log("  放件 %d/%d" % (ok, len(lay["parts"])))
    else:
        rr = br.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var out = {};
        for(var id of (ids||[])){
          var c = await eda.sch_PrimitiveComponent.get(id);
          if(!c) continue;
          if((c.getState_ComponentType && c.getState_ComponentType()) !== 'part') continue;
          var d = c.getState_Designator && c.getState_Designator();
          if(d) out[d] = id;
        }
        return out;
        """, timeout=400)
        comp = rr or {}
        log("  读回器件 %d" % len(comp))

    # ---------- 贴网络标签 ----------
    if a.stage in ("all", "labels"):
        net_of = {}
        for nm, mem in bd["nets"].items():
            if len(mem) < 2:
                continue
            an = alias.get(nm, nm)
            for ref, pin in mem:
                net_of[(ref, str(pin))] = an

        total = miss = 0
        for ref, pid in comp.items():
            rr = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'nf'};
            var ps = await c.getAllPins();
            if(!ps) return {err:'np'};
            return {pins: ps.map(function(x){return {n:String(x.getState_PinNumber()),
                     x:x.getState_X(), y:x.getState_Y()};})};
            """ % js(pid), timeout=180)
            if not rr or not rr.get("pins"):
                miss += 1
                continue
            code = "var ok=0;\n"
            for q in rr["pins"]:
                nm = net_of.get((ref, q["n"]))
                if not nm:
                    continue
                code += ("try{await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);ok++;}"
                         "catch(e){}\n" % (int(round(q["x"])), int(round(q["y"])), js(nm)))
            if code.count("createNetLabel"):
                r2 = br.ex(code + "return {ok:ok};", timeout=300) or {}
                total += r2.get("ok", 0)
        log("  引脚网络标签 %d（读脚失败 %d）" % (total, miss))

    # ---------- 连接器 ----------
    if a.stage in ("all", "conns"):
        # 连接器放图右下
        maxx = max(p["x"] for p in lay["parts"]) if lay["parts"] else 1000
        maxy = max(p["y"] for p in lay["parts"]) if lay["parts"] else 1000
        cy = maxy + 300
        cx = maxx + 300
        conns = {}
        for i, name in enumerate(("J1", "J2", "J3", "J4")):
            x = cx + (i % 2) * 260
            y = cy + (i // 2) * 700
            rr = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
            if(!c) return {err:'null'};
            var a = c.toAsync(); a.setState_Designator(%s); a.done();
            return {id:c.getState_PrimitiveId()};
            """ % (js(CONN_LIB), js(CONN_DEV), x, y, js(name)), timeout=180)
            if rr and rr.get("id"):
                conns[name] = rr["id"]
        log("  连接器 %d/4" % len(conns))

        n = 0
        for name, pid in conns.items():
            which = "up" if name in ("J1", "J2") else "dn"
            pmap = pinmap[which][name]
            rr = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'nf'};
            var ps = await c.getAllPins();
            if(!ps) return {err:'np'};
            return {pins: ps.map(function(x){return {n:String(x.getState_PinNumber()),
                     x:x.getState_X(), y:x.getState_Y()};})};
            """ % js(pid), timeout=180)
            if not rr or not rr.get("pins"):
                log("    !! %s 读脚失败" % name)
                continue
            code = "var ok=0;\n"
            for q in rr["pins"]:
                nm = pmap.get(q["n"])
                if not nm:
                    continue
                nm2 = alias.get(nm, nm)
                if ispwr(nm2):
                    code += ("try{await eda.sch_PrimitiveComponent.createNetFlag(%s,%s,%d,%d);ok++;}"
                             "catch(e){}\n" % (js(pwr_kind(nm2)), js(nm2),
                                               int(round(q["x"])), int(round(q["y"]))))
                else:
                    code += ("try{await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);ok++;}"
                             "catch(e){}\n" % (int(round(q["x"])), int(round(q["y"])), js(nm2)))
            r2 = br.ex(code + "return {ok:ok};", timeout=300) or {}
            n += r2.get("ok", 0)
            log("    %s: %d 脚" % (name, r2.get("ok", 0)))
        log("  连接器标签 %d" % n)

    # ---------- 网表 ----------
    if a.stage in ("all", "netlist"):
        rr = br.ex("""
        var f = await eda.sch_ManufactureData.getNetlistFile("v","Protel2");
        if(!f) return {err:'null'};
        return {size:f.size, text: await f.text()};
        """, timeout=300)
        if rr and rr.get("text"):
            p = os.path.join(ROOT, ".work", "auth", "netlist_b%d.net" % bno)
            open(p, "w", encoding="utf-8", newline="\n").write(rr["text"])
            log("  网表 %d 字节 -> %s" % (rr["size"], p))

    br.ex("try{await eda.dmt_EditorControl.saveDocument();}catch(e){} return {ok:1};",
          timeout=180)
    return 0


if __name__ == "__main__":
    sys.exit(main())
