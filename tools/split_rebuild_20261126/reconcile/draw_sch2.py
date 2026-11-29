#!/usr/bin/env python3
"""用网络标签（Net Label）画原理图 —— 不用网络端口。

用户明确要求：
  - 用网络标签，不用网络端口。NetPort 是层次图跨页符号，每个都带完整图形，
    236 个 port 会把图面撑得又散又乱。网络标签只是一小段文字，贴脚即可。
  - 元件紧凑排列，按功能分块，不要摊开。

关键事实（本会话实测）：
  - createNetLabel(x, y, net) 返回 undefined，但**确实创建了物件**：
    一个 Key="Name"、Value=<网名> 的 Attribute，挂在引脚上即成为网络标签。
  - 这正是 EDA 自己保存网络标签用的结构（对比 NetPort 的
    Key="Name" + Key="Global Net Name" 属性组合）。
  - 网名必须是合法标识符：不能含 $、:: 、开头的 /。
    用 .work/auth/net_alias.json 的映射（1091 个网全部合法化、零重复）。

版面（单位 10 mil）：
  功能块区：每块 260 宽 x 200 高，10 块/行，块内器件符号居中，
            引脚标签贴着符号边缘，整体紧凑
  接缝区：底部一列，按网名逐行排，短标签紧靠
  连接器：右侧 4 个竖排，J1/J2（向上）、J3/J4（向下）
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, ".work", "auth", "B04_build.json")
PINMAP = os.path.join(ROOT, ".work", "auth", "conn_pinmap.json")
BOARDS = os.path.join(ROOT, ".work", "auth", "b04a_boards.json")
PLACE = os.path.join(ROOT, ".work", "auth", "place_ident.json")

CONN_DEV = "cd6a313dd4244830a76d15be4aea185a"
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"

PWR_SET = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}

# 紧凑版面
BLOCK_W = 300
BLOCK_H = 220
PER_ROW = 8
GAP_X = 20
GAP_Y = 20
SEAM_ROW_H = 30
CONN_X = 3400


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


class Drafter:
    def __init__(self, board_no):
        self.bno = board_no
        self.build = json.load(open(BUILD, encoding="utf-8"))
        self.pinmap = json.load(open(PINMAP, encoding="utf-8"))
        self.boards = json.load(open(BOARDS, encoding="utf-8"))
        self.place = json.load(open(PLACE, encoding="utf-8"))
        self.bd = self.build["boards"][board_no - 1]
        self.pm = self.pinmap["boards"][board_no - 1]
        self.binfo = self.boards["B04A-%d_CONV1" % board_no]
        self.comp = {}

    # ---------- 功能排序 ----------
    def _order(self):
        front = list(self.bd["front"])

        def kind(f):
            c = f["cname"]
            if "27C" in c:
                return 0
            if "157" in c:
                return 1
            if "574" in c or "273" in c:
                return 2
            if "86" in c or "283" in c:
                return 3
            if f.get("kind") == "LED" or f["ref"].startswith("LED"):
                return 4
            return 5

        adj = {}
        for nm, mem in self.bd["nets"].items():
            refs = {r for r, p in mem}
            for r in refs:
                adj.setdefault(r, set()).update(refs - {r})

        bykind = {}
        for f in front:
            bykind.setdefault(kind(f), []).append(f)

        out = []
        for k in sorted(bykind):
            rem = {f["ref"]: f for f in bykind[k]}
            placed = set()
            while rem:
                key = (lambda f: len(adj.get(f["ref"], set()) & placed)) if placed \
                    else (lambda f: len(adj.get(f["ref"], set()) & set(rem)))
                nxt = max(rem.values(), key=key)
                out.append(nxt)
                placed.add(nxt["ref"])
                del rem[nxt["ref"]]
        return out

    # ---------- 版面 ----------
    def layout(self):
        order = self._order()
        n = len(order)
        nrow = max(1, math.ceil(n / PER_ROW))
        dev_top = 200

        blocks = []
        for i, f in enumerate(order):
            r, c = divmod(i, PER_ROW)
            blocks.append({
                "ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
                "x": 200 + c * (BLOCK_W + GAP_X),
                "y": dev_top + r * (BLOCK_H + GAP_Y),
            })

        # 背面件紧贴其 LED
        byref = {b["ref"]: b for b in blocks}
        backs = []
        for f in self.bd["back"]:
            a = byref.get(f.get("anchor_led"))
            if a:
                n_prior = len([z for z in backs if z.get("anchor") == f.get("anchor_led")])
                x = a["x"] + 150 + 60 * n_prior
                y = a["y"] + 120
            else:
                x, y = 200, dev_top + nrow * (BLOCK_H + GAP_Y) + 100
            backs.append({"ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
                          "x": x, "y": y, "anchor": f.get("anchor_led")})

        # 接缝区：器件区下方，一网一行，两列
        seam_y0 = dev_top + nrow * (BLOCK_H + GAP_Y) + 300
        def seam_labels(nets, y0):
            out = []
            for i, nm in enumerate(sorted(nets)):
                c, r = divmod(i, 60)
                out.append({"net": nm,
                            "x": 200 + c * 1600,
                            "y": y0 + r * SEAM_ROW_H})
            return out

        up = seam_labels(self.bd["seam_up"], seam_y0)
        dn = seam_labels(self.bd["seam_dn"], seam_y0 + 60 * SEAM_ROW_H + 200)

        nrows_dn = math.ceil(max(1, len(self.bd["seam_dn"])) / 60)
        conn_y0 = seam_y0 + 60 * SEAM_ROW_H + 200 + nrows_dn * SEAM_ROW_H + 300

        conns = {
            "J1": {"x": CONN_X, "y": seam_y0},
            "J2": {"x": CONN_X + 400, "y": seam_y0},
            "J3": {"x": CONN_X, "y": conn_y0},
            "J4": {"x": CONN_X + 400, "y": conn_y0},
        }
        return {"blocks": blocks, "backs": backs, "up": up, "dn": dn,
                "conns": conns}

    # ---------- EDA 操作 ----------
    def open_page(self):
        r = br.ex("""
        var bs = await eda.dmt_Board.getAllBoardsInfo();
        var b = bs.find(function(x){return x.uuid === %s;});
        if(!b) return {err:'no board'};
        var pg = (b.schematic.page || [])[0];
        await eda.dmt_EditorControl.openDocument(pg.uuid);
        await eda.dmt_EditorControl.waitForDocumentReady(pg.uuid);
        return {page: pg.uuid, name: pg.name};
        """ % js(self.binfo["u"]), timeout=180)
        if not r or r.get("err"):
            raise RuntimeError("open failed %s" % r)
        self.page = r["page"]
        log("  图纸 %s" % r["name"])

    def clear(self):
        r = br.ex("""
        var c = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        if(c && c.length) await eda.sch_PrimitiveComponent.delete(c);
        var a = await eda.sch_PrimitiveAttribute.getAllPrimitiveId();
        if(a && a.length) await eda.sch_PrimitiveAttribute.delete(a);
        return {c:(await eda.sch_PrimitiveComponent.getAllPrimitiveId()||[]).length,
                a:(await eda.sch_PrimitiveAttribute.getAllPrimitiveId()||[]).length};
        """, timeout=400)
        log("  清空: 剩 器件%d 属性%d" % (r.get("c", -1), r.get("a", -1)))

    def place_parts(self, parts):
        ok = 0
        for b in parts:
            pi = self.place.get("%s|%s" % (b["cname"], b["fp"])) or {}
            lib, dev = pi.get("lib"), pi.get("uuid")
            if not lib or not dev:
                log("    !! %s 缺库" % b["ref"])
                continue
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
            if(!c) return {err:'null'};
            await new Promise(function(ok){setTimeout(ok,0);});
            var a = c.toAsync(); a.setState_Designator(%s); a.done();
            return {id:c.getState_PrimitiveId()};
            """ % (js(lib), js(dev), b["x"], b["y"], js(b["ref"])), timeout=180)
            if r and r.get("id"):
                self.comp[b["ref"]] = r["id"]
                ok += 1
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

    def label_pins(self):
        """每个引脚贴一个网络标签（小文字），不创建任何 Port 图形。"""
        alias = json.load(open(os.path.join(ROOT, ".work", "auth",
                                           "net_alias.json"), encoding="utf-8"))
        net_of = {}
        for nm, mem in self.bd["nets"].items():
            if len(mem) < 2:
                continue
            an = alias.get(nm, nm)
            for ref, pin in mem:
                net_of[(ref, str(pin))] = an

        parts = [{"ref": b["ref"]} for b in self.lay["blocks"]]
        have = {p["ref"] for p in parts}
        for b in self.bd["back"]:
            if b["ref"] not in have:
                parts.append({"ref": b["ref"]})

        total = miss = 0
        for p in parts:
            pid = self.comp.get(p["ref"])
            if not pid:
                miss += 1
                continue
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'nf'};
            var ps = await c.getAllPins();
            if(!ps) return {err:'np'};
            return {pins:ps.map(function(x){return {n:String(x.getState_PinNumber()),
                     x:x.getState_X(), y:x.getState_Y()};})};
            """ % js(pid), timeout=180)
            if not r or not r.get("pins"):
                miss += 1
                continue
            code = "var ok=0,no=0;\n"
            for q in r["pins"]:
                nm = net_of.get((p["ref"], q["n"]))
                if not nm:
                    continue
                code += ("try{await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);ok++;}"
                         "catch(e){no++;}\n" % (int(q["x"]), int(q["y"]), js(nm)))
            code += "return {ok:ok,no:no};"
            rr = br.ex(code, timeout=300) or {}
            total += rr.get("ok", 0)
        log("  引脚网络标签 %d（缺件 %d）" % (total, miss))
        return total

    def seam_labels(self):
        n = 0
        for kind in ("up", "dn"):
            for p in self.lay[kind]:
                r = br.ex("""
                try{ await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);
                     return {ok:1}; }catch(e){ return {ok:0}; }
                """ % (int(p["x"]), int(p["y"]), js(p["net"])), timeout=120)
                n += (r or {}).get("ok", 0)
        log("  接缝区标签 %d" % n)
        return n

    def place_conns(self):
        made = {}
        for name, pos in self.lay["conns"].items():
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
            if(!c) return {err:'null'};
            var a = c.toAsync(); a.setState_Designator(%s); a.done();
            return {id:c.getState_PrimitiveId()};
            """ % (js(CONN_LIB), js(CONN_DEV), pos["x"], pos["y"], js(name)),
                timeout=180)
            if r and r.get("id"):
                made[name] = r["id"]
        log("  连接器 %d/4 %s" % (len(made), list(made)))
        self.conns = made
        return made

    def label_conns(self):
        """给连接器每脚贴标签。跨 stage 时 self.conns 为空，
        所以这里按位号从图面重新找连接器。"""
        made = dict(getattr(self, "conns", {}) or {})
        if len(made) < 4:
            r = br.ex("""
            var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
            var out = {};
            for(var id of (ids||[])){
              try{
                var c = await eda.sch_PrimitiveComponent.get(id);
                if(!c) continue;
                var d = c.getState_Designator && c.getState_Designator();
                if(d && ['J1','J2','J3','J4'].indexOf(d) >= 0) out[d] = id;
              }catch(e){}
            }
            return out;
            """, timeout=300)
            made.update(r or {})
        log("  连接器定位 %d/4: %s" % (len(made), sorted(made)))

        n = 0
        for name in ("J1", "J2", "J3", "J4"):
            pid = made.get(name)
            if not pid:
                log("    !! %s 未找到" % name)
                continue
            which = "up" if name in ("J1", "J2") else "dn"
            pins_map = self.pm[which][name]
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'nf'};
            var ps = await c.getAllPins();
            if(!ps) return {err:'np'};
            return {pins:ps.map(function(x){return {n:String(x.getState_PinNumber()),
                     x:x.getState_X(), y:x.getState_Y()};})};
            """ % js(pid), timeout=180)
            if not r or not r.get("pins"):
                log("    !! %s 读脚失败" % name)
                continue
            code = "var ok=0;\n"
            for q in r["pins"]:
                nm = pins_map.get(q["n"])
                if not nm:
                    continue
                if ispwr(nm):
                    code += ("try{await eda.sch_PrimitiveComponent.createNetFlag(%s,%s,%d,%d);ok++;}"
                             "catch(e){}\n" % (js(pwr_kind(nm)), js(nm),
                                               int(q["x"]), int(q["y"])))
                else:
                    code += ("try{await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);ok++;}"
                             "catch(e){}\n" % (int(q["x"]), int(q["y"]), js(nm)))
            rr = br.ex(code, timeout=300) or {}
            n += rr.get("ok", 0)
            log("    %s: %d 脚" % (name, rr.get("ok", 0)))
        log("  连接器标签合计 %d" % n)
        return n

    def save(self):
        br.ex("try{await eda.dmt_EditorControl.saveDocument();}catch(e){} return {ok:1};",
              timeout=180)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--stage", default="all",
                    choices=["all", "parts", "labels", "conns", "netlist"])
    a = ap.parse_args()

    D = Drafter(a.board)
    log("=" * 88)
    log("画原理图（网络标签法）  板 %d" % a.board)
    log("=" * 88)
    D.lay = D.layout()
    log("  正面 %d  背面 %d  上接缝 %d  下接缝 %d"
        % (len(D.lay["blocks"]), len(D.lay["backs"]),
           len(D.bd["seam_up"]), len(D.bd["seam_dn"])))

    D.open_page()

    if a.stage in ("labels", "conns", "netlist"):
        D.rescan()

    if a.stage in ("all", "parts"):
        D.clear()
        D.place_parts(D.lay["blocks"] + D.lay["backs"])
        D.rescan()

    if a.stage in ("all", "labels"):
        D.label_pins()
        D.seam_labels()

    if a.stage in ("all", "conns"):
        D.place_conns()
        D.label_conns()

    if a.stage in ("all", "netlist"):
        r = br.ex("""
        var f = await eda.sch_ManufactureData.getNetlistFile("v","Protel2");
        if(!f) return {err:'null'};
        return {name:f.name, size:f.size, text: await f.text()};
        """, timeout=300)
        if r and r.get("text"):
            p = os.path.join(ROOT, ".work", "auth", "netlist_b%d.net" % a.board)
            open(p, "w", encoding="utf-8", newline="\n").write(r["text"])
            log("  网表 %d 字节 -> %s" % (r["size"], p))

    D.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
