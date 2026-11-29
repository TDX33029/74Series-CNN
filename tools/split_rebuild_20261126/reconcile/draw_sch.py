#!/usr/bin/env python3
"""按接缝集中区 + 4 连接器符号 的方式画一块板的原理图。

版面布局（单位 0.01 inch，即 10 mil）：

  y=200   ┌──────────────────────────────────────────────┐
          │  向上接缝区 J1(左)  J2(右)                    │
          │  电源符号 + 每网一个 NetPort                   │
  y=~1200 ├──────────────────────────────────────────────┤
          │  器件功能块区（按类型聚拢，5 块/行）            │
  y=~2400 ├──────────────────────────────────────────────┤
          │  向下接缝区 J3(左)  J4(右)                    │
  y=~3400 └──────────────────────────────────────────────┘

连接方式（网表法）：
  1. 每个器件引脚上贴一个 NetPort(direction, net, pinX, pinY)
  2. 接缝区里同一网的 NetPort 也贴一个（同名 -> 自动合并成一个网）
  3. 连接器符号 J1..J4 的每个信号脚也贴同名 NetPort
  4. 电源脚用 createNetFlag('Power'/'Ground', net, x, y)

分步执行，每步之间有回读，避免一次性提交过多导致桥超时。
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

CONN_DEV = "cd6a313dd4244830a76d15be4aea185a"   # 30p x 2 = 60 脚排针
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"

PWR_SET = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}

# 版面
MARGIN = 200
BLOCK_W = 520
BLOCK_H = 300
GAP_X = 120
GAP_Y = 160
PER_ROW = 5
SEAM_PITCH_X = 260        # 接缝区内网之间的水平间距
SEAM_PITCH_Y = 60         # 每行一个网
SEAM_COL_W = 900
CONN_W = 760
CONN_H = 900


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR_SET or nm.endswith("::GND")


def pwr_kind(nm):
    if nm in ("GND", "AGND", "DGND") or nm.endswith("::GND"):
        return "Ground"
    return "Power"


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
        key = "B04A-%d_CONV1" % board_no
        self.binfo = self.boards[key]
        self.comp = {}      # ref -> primitiveId

    # ---------- 版面计算 ----------
    def layout(self):
        front = self._functional_order()
        n = len(front)
        nrow = max(1, math.ceil(n / PER_ROW))
        dev_top = MARGIN + 1000
        dev_h = nrow * (BLOCK_H + GAP_Y)
        seam_dn_y = dev_top + dev_h + 200
        seam_up_y = MARGIN + 100

        blocks = []
        for i, f in enumerate(front):
            r, c = divmod(i, PER_ROW)
            blocks.append({
                "ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
                "x": MARGIN + 900 + c * (BLOCK_W + GAP_X),
                "y": dev_top + r * (BLOCK_H + GAP_Y),
            })

        # 背面件（LED 组的 Q/R）紧跟在其 LED 块右侧，形成"驱动对"
        frontbyref = {b["ref"]: b for b in blocks}
        backs = []
        for f in self.bd["back"]:
            anchor = f.get("anchor_led")
            ab = frontbyref.get(anchor)
            if ab:
                x = ab["x"] + BLOCK_W // 2 + 30
                y = ab["y"] + 120 + 90 * len([z for z in backs if z.get("anchor") == anchor])
            else:
                # 无 LED 归属的背面散件：放到最下方一排
                x = MARGIN + 900 + (len(backs) % PER_ROW) * (BLOCK_W + GAP_X)
                y = dev_top + dev_h + 200
            backs.append({"ref": f["ref"], "cname": f["cname"], "fp": f["fp"],
                          "x": x, "y": y, "anchor": anchor})

        # 接缝区：每个网一个 NetPort
        def seam_ports(nets, y0):
            ports = []
            for i, nm in enumerate(sorted(nets)):
                c, r = divmod(i, 10)
                ports.append({
                    "net": nm,
                    "x": MARGIN + c * SEAM_PITCH_X * 1.0,
                    "y": y0 + r * SEAM_PITCH_Y,
                })
            return ports

        up_ports = seam_ports(self.bd["seam_up"], seam_up_y + 120)
        dn_ports = seam_ports(self.bd["seam_dn"], seam_dn_y + 120)

        # 连接器位置（右上/右下）
        cx1 = MARGIN + 10 * SEAM_PITCH_X + 200
        conns = {
            "J1": {"x": cx1, "y": seam_up_y + 150},
            "J2": {"x": cx1 + CONN_W + 120, "y": seam_up_y + 150},
            "J3": {"x": cx1, "y": seam_dn_y + 150},
            "J4": {"x": cx1 + CONN_W + 120, "y": seam_dn_y + 150},
        }

        return {"blocks": blocks, "backs": backs,
                "up_ports": up_ports, "dn_ports": dn_ports,
                "conns": conns, "seam_up_y": seam_up_y, "seam_dn_y": seam_dn_y,
                "dev_top": dev_top}

    def _functional_order(self):
        """功能块排序：按器件类别分组，组内按网表邻接聚拢。

        原则（用户要求：功能块、信号左→右）：
          1. 先按类别分组：存储(EPROM) -> 选择器 -> 锁存器 -> 门电路 -> LED
          2. 组内用网表邻接做贪心聚类：和已放置器件连得多的先放，
             这样相连的器件在版面上相邻，信号走向自然
        """
        front = list(self.bd["front"])
        def kind(f):
            c = f["cname"]
            if "27C" in c or "EPROM" in c:
                return 0
            if "157" in c:
                return 1
            if "574" in c or "273" in c:
                return 2
            if "86" in c or "XOR" in c:
                return 3
            if f.get("kind") == "LED" or f["ref"].startswith("LED"):
                return 4
            return 5

        bykind = {}
        for f in front:
            bykind.setdefault(kind(f), []).append(f)

        # 网表邻接（ref -> set(ref)）
        adj = {}
        for nm, mem in self.bd["nets"].items():
            refs = {r for r, p in mem}
            for r in refs:
                adj.setdefault(r, set()).update(refs - {r})

        order = []
        for k in sorted(bykind):
            group = bykind[k]
            remaining = {f["ref"]: f for f in group}
            # 从连接最多的开始，然后每次取与已放集合连接最多的
            placed = set()
            while remaining:
                if not placed:
                    nxt = max(remaining.values(),
                              key=lambda f: len(adj.get(f["ref"], set()) & set(remaining)))
                else:
                    nxt = max(remaining.values(),
                              key=lambda f: len(adj.get(f["ref"], set()) & placed))
                order.append(nxt)
                placed.add(nxt["ref"])
                del remaining[nxt["ref"]]
        return order

    # ---------- 打开本板图纸 ----------
    def open_page(self):
        r = br.ex("""
        var bs = await eda.dmt_Board.getAllBoardsInfo();
        var b = bs.find(function(x){return x.uuid === %s;});
        if(!b) return {err:'board not found'};
        var pg = (b.schematic.page || [])[0];
        await eda.dmt_EditorControl.openDocument(pg.uuid);
        await eda.dmt_EditorControl.waitForDocumentReady(pg.uuid);
        return {page: pg.uuid, name: pg.name};
        """ % js(self.binfo["u"]), timeout=180)
        if not r or r.get("err"):
            raise RuntimeError("open page failed: %s" % r)
        self.page = r["page"]
        log("  图纸 %s (%s)" % (r["name"], r["page"]))

    # ---------- 清空 ----------
    def clear(self):
        r = br.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        if(ids && ids.length){ await eda.sch_PrimitiveComponent.delete(ids); }
        var a = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        return {removed: ids?ids.length:0, left: a?a.length:0};
        """, timeout=240)
        log("  清空: 删 %d 剩 %d" % (r.get("removed", 0), r.get("left", 0)))

    # ---------- 重新扫描已放置的元件（跨进程恢复状态） ----------
    def rescan(self):
        """从图纸读回所有器件，按位号建 ref->primitiveId 映射。
        每个 stage 独立进程运行，必须靠这个恢复 self.comp。"""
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
        self.comp = {}
        for x in (r or []):
            if x.get("d"):
                self.comp[x["d"]] = x["id"]
        log("  读回器件 %d 个" % len(self.comp))

    # ---------- 放器件 ----------
    def place_parts(self, blocks):
        ok = 0
        for b in blocks:
            pi = self.place.get("%s|%s" % (b["cname"], b["fp"])) or {}
            lib, dev = pi.get("lib"), pi.get("uuid")
            if not lib or not dev:
                log("    !! %s 无库 UUID" % b["ref"])
                continue
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
            if(!c) return {err:'null'};
            return {id:c.getState_PrimitiveId()};
            """ % (js(lib), js(dev), b["x"], b["y"]), timeout=180)
            if r and r.get("id"):
                self.comp[b["ref"]] = r["id"]
                ok += 1
            else:
                log("    !! 放件失败 %s %s" % (b["ref"], r))
        log("  放件 %d/%d" % (ok, len(blocks)))
        return ok

    # ---------- 设位号 ----------
    def set_desig(self, blocks):
        n = 0
        for b in blocks:
            pid = self.comp.get(b["ref"])
            if not pid:
                continue
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'not found'};
            var a = c.toAsync();
            a.setState_Designator(%s);
            a.done();
            return {ok:true};
            """ % (js(pid), js(b["ref"])), timeout=120)
            if r and r.get("ok"):
                n += 1
        log("  设位号 %d/%d" % (n, len(blocks)))

    # ---------- 贴引脚 NetPort ----------
    def stub_pins(self, blocks):
        """给每个引脚贴 NetPort。引脚->网 的映射来自 bd['nets']。

        正面器件（IC/LED）和背面器件（LED 组的 Q/R）都要贴：
        背面件虽然物理上在 PCB 反面，原理图上仍必须与 LED 同网，
        否则 LED 的阳极/阴极会悬空成自动网名，网表对不上。
        单点网（只连本器件）不贴，避免图面噪音。"""
        net_of = {}
        for nm, mem in self.bd["nets"].items():
            if len(mem) < 2:
                continue
            for ref, pin in mem:
                net_of[(ref, str(pin))] = nm

        # 正面 + 背面器件都要贴
        allparts = [{"ref": b["ref"]} for b in blocks]
        have = {x["ref"] for x in allparts}
        for b in self.bd["back"]:
            if b["ref"] not in have:
                allparts.append({"ref": b["ref"]})

        total = 0
        fail = 0
        for b in allparts:
            pid = self.comp.get(b["ref"])
            if not pid:
                fail += 1
                continue
            # 一次性取全部引脚坐标与网名，减少调用次数
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'not found'};
            var pins = await c.getAllPins();
            if(!pins) return {err:'no pins'};
            return {pins: pins.map(function(p){
              return {num:String(p.getState_PinNumber()), x:p.getState_X(), y:p.getState_Y()};
            })};
            """ % js(pid), timeout=180)
            if not r or not r.get("pins"):
                fail += 1
                continue

            # 组装本器件所有要贴的端口，用一次批量调用
            jobs = []
            for p in r["pins"]:
                nm = net_of.get((b["ref"], p["num"]))
                if not nm:
                    continue
                jobs.append({"net": nm, "x": p["x"], "y": p["y"],
                             "dir": self._dir(nm)})
            if not jobs:
                continue
            code = "var out=[];\n"
            for j in jobs:
                code += ("try{ var o=await eda.sch_PrimitiveComponent.createNetPort("
                         "%s,%s,%d,%d); out.push(o?1:0);}catch(e){out.push(0);}\n"
                         % (js(j["dir"]), js(j["net"]), int(j["x"]), int(j["y"])))
            code += "return {n:out.length, ok:out.reduce(function(a,b){return a+b;},0)};"
            rr = br.ex(code, timeout=300)
            total += (rr or {}).get("ok", 0)
        log("  引脚端口 %d 个（失败器件 %d）" % (total, fail))
        return total

    def _dir(self, nm):
        """方向只影响符号外观，不影响连通性。输入类用 IN，其余 BI。"""
        if nm.endswith("_Y") or nm.endswith("_O") or "OUT" in nm:
            return "OUT"
        return "BI"

    # ---------- 接缝区端口 ----------
    def seam_ports(self, lay):
        n = 0
        for kind in ("up_ports", "dn_ports"):
            for p in lay[kind]:
                r = br.ex("""
                try{ var o=await eda.sch_PrimitiveComponent.createNetPort(
                  "BI",%s,%d,%d); return {ok:o?1:0}; }catch(e){ return {ok:0,e:String(e)}; }
                """ % (js(p["net"]), int(p["x"]), int(p["y"])), timeout=120)
                n += (r or {}).get("ok", 0)
        log("  接缝区端口 %d 个" % n)
        return n

    # ---------- 连接器 ----------
    def place_conns(self, conns):
        made = {}
        for name, pos in conns.items():
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", 0, false, true, true);
            if(!c) return {err:'null'};
            return {id:c.getState_PrimitiveId()};
            """ % (js(CONN_LIB), js(CONN_DEV), pos["x"], pos["y"]), timeout=180)
            if r and r.get("id"):
                made[name] = r["id"]
                br.ex("""
                var c = await eda.sch_PrimitiveComponent.get(%s);
                var a = c.toAsync(); a.setState_Designator(%s); a.done();
                return {ok:true};
                """ % (js(r["id"]), js(name)), timeout=120)
        log("  连接器 %d/4: %s" % (len(made), list(made)))
        return made

    def conn_ports(self, made):
        """给连接器每个脚贴 NetPort（电源脚用 NetFlag）。"""
        n = 0
        for name, pid in made.items():
            which = "up" if name in ("J1", "J2") else "dn"
            pins_map = self.pm[which][name]
            r = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'not found'};
            var pins = await c.getAllPins();
            if(!pins) return {err:'no pins'};
            return {pins: pins.map(function(p){
              return {num:String(p.getState_PinNumber()), x:p.getState_X(), y:p.getState_Y()};
            })};
            """ % js(pid), timeout=180)
            if not r or not r.get("pins"):
                log("    !! %s 读引脚失败" % name)
                continue
            jobs = []
            for p in r["pins"]:
                nm = pins_map.get(p["num"])
                if not nm:
                    continue
                jobs.append({"net": nm, "x": p["x"], "y": p["y"]})
            code = "var out=[];\n"
            for j in jobs:
                if ispwr(j["net"]):
                    code += ("try{ var o=await eda.sch_PrimitiveComponent.createNetFlag("
                             "%s,%s,%d,%d); out.push(o?1:0);}catch(e){out.push(0);}\n"
                             % (js(pwr_kind(j["net"])), js(j["net"]),
                                int(j["x"]), int(j["y"])))
                else:
                    code += ("try{ var o=await eda.sch_PrimitiveComponent.createNetPort("
                             "\"BI\",%s,%d,%d); out.push(o?1:0);}catch(e){out.push(0);}\n"
                             % (js(j["net"]), int(j["x"]), int(j["y"])))
            code += "return {n:out.length, ok:out.reduce(function(a,b){return a+b;},0)};"
            rr = br.ex(code, timeout=300)
            got = (rr or {}).get("ok", 0)
            n += got
            log("    %s: %d 脚贴好" % (name, got))
        log("  连接器端口合计 %d" % n)
        return n

    def save(self):
        br.ex("""
        try{ await eda.dmt_EditorControl.saveDocument(); }catch(e){}
        return {ok:true};
        """, timeout=180)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--stage", default="all",
                    choices=["all", "parts", "ports", "conns", "netlist"])
    a = ap.parse_args()

    D = Drafter(a.board)
    log("=" * 88)
    log("画原理图  板 %d   器件 %d  上接缝 %d  下接缝 %d"
        % (a.board, len(D.bd["front"]), len(D.bd["seam_up"]), len(D.bd["seam_dn"])))
    log("=" * 88)

    lay = D.layout()
    log("  布局: 功能块 %d  上端口 %d  下端口 %d"
        % (len(lay["blocks"]), len(lay["up_ports"]), len(lay["dn_ports"])))

    D.open_page()

    if a.stage in ("ports", "conns", "netlist"):
        D.rescan()

    if a.stage in ("all", "parts"):
        D.clear()
        allb = lay["blocks"] + lay.get("backs", [])
        D.place_parts(allb)
        D.set_desig(allb)
        D.rescan()
    if a.stage in ("all", "ports"):
        D.stub_pins(allb)
        D.seam_ports(lay)
    if a.stage in ("all", "conns"):
        made = D.place_conns(lay["conns"])
        D.conn_ports(made)
    if a.stage == "netlist":
        pass

    if a.stage in ("all", "netlist"):
        r = br.ex("""
        var f = await eda.sch_ManufactureData.getNetlistFile("v","Protel2");
        if(!f) return {err:'null'};
        return {name:f.name, size:f.size, text: await f.text()};
        """, timeout=300)
        if r and r.get("text"):
            p = os.path.join(ROOT, ".work", "auth",
                             "netlist_b%d.net" % a.board)
            open(p, "w", encoding="utf-8", newline="\n").write(r["text"])
            nets = r["text"].count("\n)")
            log("  网表 %s %d 字节 -> %s" % (r["name"], r["size"], p))
            # 统计网数
            import re
            m = re.findall(r"^\($", r["text"], re.M)
            log("  网表段数 ~%d" % len(m))
        else:
            log("  !! 网表导出失败 %s" % r)

    D.save()
    log("")
    log("  元件总数: %d" % len(D.comp))
    return 0


if __name__ == "__main__":
    sys.exit(main())
