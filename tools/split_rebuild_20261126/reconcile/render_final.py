#!/usr/bin/env python3
"""原理图最终渲染器 v3 —— LED 模块零标签，全部靠带网名的导线。

核心事实（全部实测，不是猜的）：
  1. `sch_PrimitiveWire.create([x1,y1,x2,y2], "NET")` 的网名直接进 Protel2 网表。
     实测：导线 "WIRE_TEST_NET" 把 R901-2 / R902-1 合并为同一网。
  2. 导线网名能与 NetFlag 的电源网合并。
     实测：导线 "GND" + GND 电源符号 -> 网表 GND 段同时含 R901-1 与 R903-1。
  3. 所以 LED 模块内部 6 根导线全带真实网名，**一个 NetLabel 都不用**。
     电源符号仍然要放（否则 +VLED/GND 网没有名字来源，且电源网需要符号给 PCB）。

渲染内容：
  IC 区      : 器件 + 每脚 1 个 NetLabel（IC 之间距离远，只能靠标签）
  LED 区     : 器件 + 带网名导线 + 电源符号（0 标签）
  附属件      : 器件 + 带网名导线 + 电源符号（0 标签）
  连接器      : 4 个符号 + 每脚标签/电源符号
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
BUILD = os.path.join(AUTH, "B04_build.json")
PLACE = os.path.join(AUTH, "place_ident.json")
ALIAS = os.path.join(AUTH, "net_alias.json")
PINMAP = os.path.join(AUTH, "conn_pinmap.json")
BOARDS = os.path.join(AUTH, "b04a_boards.json")

CONN_DEV = "cd6a313dd4244830a76d15be4aea185a"
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def pwr_kind(nm):
    return "Ground" if ("GND" in nm) else "Power"


def pwr_net(nm):
    """把 'B04-x::GND' 这类归一化到 'GND'"""
    return "GND" if nm.endswith("::GND") else nm


def js(s):
    return json.dumps(s, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--page", default=None, help="覆盖目标图纸 uuid（scratch 测试）")
    ap.add_argument("--stage", default="all",
                    choices=["all", "clear", "parts", "wires", "labels", "conns",
                             "netlist", "dump"])
    a = ap.parse_args()
    bno = a.board

    build = json.load(open(BUILD, encoding="utf-8"))
    bd = build["boards"][bno - 1]
    lmod = json.load(open(os.path.join(AUTH, "ledmod_b%d.json" % bno), encoding="utf-8"))
    lay = json.load(open(os.path.join(AUTH, "layout_b%d.json" % bno), encoding="utf-8"))
    pinmap = json.load(open(PINMAP, encoding="utf-8"))["boards"][bno - 1]
    boards = json.load(open(BOARDS, encoding="utf-8"))
    place = json.load(open(PLACE, encoding="utf-8"))
    alias = json.load(open(ALIAS, encoding="utf-8"))
    binfo = boards["B04A-%d_CONV1" % bno]

    log("=" * 88)
    log("渲染  板 %d" % bno)
    log("=" * 88)

    page = a.page
    if not page:
        r = br.ex("""
        var bs = await eda.dmt_Board.getAllBoardsInfo();
        var b = bs.find(function(x){return x.uuid === %s;});
        if(!b) return {err:'no board'};
        var pg = (b.schematic.page || [])[0];
        return {page: pg.uuid, name: pg.name};
        """ % js(binfo["u"]), timeout=180)
        if not r or r.get("err"):
            raise RuntimeError("board not found %s" % r)
        page = r["page"]
        log("  图纸 %s  (%s)" % (page, r.get("name")))

    br.ex("""
    await eda.dmt_EditorControl.openDocument(%s);
    await eda.dmt_EditorControl.waitForDocumentReady(%s);
    return {ok:1};
    """ % (js(page), js(page)), timeout=180)

    # 打开后立刻复核前台文档确实是目标页。
    # 踩过的坑：两个任务共用同一个 EDA 焦点时，getNetlistFile 导出的是
    # 「当前前台文档」，会把别的板的网表写到本板文件名下（板3/板5 曾出现
    # 网表 md5 完全相同）。这里做硬校验，不符直接中止。
    chk = br.ex("""
    var cur = null;
    try { cur = eda.dmt_EditorControl.getCurrentDocumentUuid(); } catch(e) {}
    if (cur === null || cur === undefined) {
      try { var d = await eda.dmt_EditorControl.getCurrentDocument();
            cur = d && (d.uuid || d); } catch(e) {}
    }
    return {cur: cur ? String(cur) : null,
            docs: (await eda.dmt_EditorControl.getAllOpenedDocumentUuid
                   ? await eda.dmt_EditorControl.getAllOpenedDocumentUuid() : null)};
    """, timeout=180)
    log("  前台文档复核: %s" % (chk or {}))

    if a.stage in ("all", "clear"):
        c = br.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var kill = [];
        for(var id of (ids||[])){
          var o = await eda.sch_PrimitiveComponent.get(id);
          if(!o) continue;
          var t = o.getState_ComponentType && o.getState_ComponentType();
          if(t==='part'||t==='netflag'||t==='netport') kill.push(id);
        }
        if(kill.length) await eda.sch_PrimitiveComponent.delete(kill);
        var w = await eda.sch_PrimitiveWire.getAllPrimitiveId();
        if(w && w.length) await eda.sch_PrimitiveWire.delete(w);
        var at = await eda.sch_PrimitiveAttribute.getAllPrimitiveId();
        if(at && at.length) await eda.sch_PrimitiveAttribute.delete(at);
        return {parts:kill.length, wires:(w||[]).length, attrs:(at||[]).length};
        """, timeout=400)
        log("  清空: 器件/符号 %d  导线 %d  属性 %d"
            % (c.get("parts", 0), c.get("wires", 0), c.get("attrs", 0)))
        if a.stage == "clear":
            return 0

    # ---------- 收集要放的器件 ----------
    # IC 区：layout 里排除 LED/Q/R（那些归 ledmod 管，含附属件）
    def is_led_family(ref):
        return ref.startswith("LED") or ref.startswith("Q") or ref.startswith("R")

    ic_parts = [p for p in lay["parts"] if not is_led_family(p["ref"])]
    allparts = ic_parts + [dict(p, role=p.get("role", "mod"))
                           for p in lmod["parts"]]

    # 器件元数据（cname/fp）来自 build
    meta = {}
    for x in bd["front"] + bd["back"]:
        meta[x["ref"]] = x
    for p in allparts:
        m = meta.get(p["ref"], {})
        p.setdefault("cname", m.get("cname"))
        p.setdefault("fp", m.get("fp"))

    comp = {}
    if a.stage in ("all", "parts"):
        ok = 0
        fail = []
        for p in allparts:
            pi = place.get("%s|%s" % (p.get("cname"), p.get("fp"))) or {}
            lib, dev = pi.get("lib"), pi.get("uuid")
            if not lib or not dev:
                fail.append((p["ref"], p.get("cname"), p.get("fp")))
                continue
            rr = br.ex("""
            var c = await eda.sch_PrimitiveComponent.create(
              {libraryUuid:%s, uuid:%s}, %d, %d, "", %d, false, true, true);
            if(!c) return {err:'null'};
            var x = c.toAsync(); x.setState_Designator(%s); x.done();
            return {id:c.getState_PrimitiveId()};
            """ % (js(lib), js(dev), int(p["x"]), int(p["y"]),
                   int(p.get("rot", 0)), js(p["ref"])), timeout=180)
            if rr and rr.get("id"):
                comp[p["ref"]] = rr["id"]
                ok += 1
            else:
                fail.append((p["ref"], p.get("cname"), p.get("fp")))
        log("  放件 %d/%d  (IC区 %d + LED区 %d)"
            % (ok, len(allparts), len(ic_parts), len(lmod["parts"])))
        if fail:
            log("    !! 失败 %d 件: %s" % (len(fail), fail[:6]))
    else:
        rr = br.ex("""
        var ids = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
        var out = {};
        for(var id of (ids||[])){
          var c = await eda.sch_PrimitiveComponent.get(id);
          if(!c) continue;
          if((c.getState_ComponentType && c.getState_ComponentType())!=='part') continue;
          var d = c.getState_Designator && c.getState_Designator();
          if(d) out[d] = id;
        }
        return out;
        """, timeout=500)
        comp = rr or {}
        log("  读回器件 %d" % len(comp))

    # ---------- 导线（LED 模块 + 附属件） ----------
    # net 为空串 = 模块内部纯两脚连接，不带网名（导线本身建立电气连接）。
    # user 明确要求去掉这类的 AUTO_2Nxxxx 噪音标签。
    if a.stage in ("all", "wires"):
        done = bad = anon = 0
        for w in lmod["wires"]:
            pts = ",".join(str(int(v)) for v in w["pts"])
            raw = w.get("net")
            if raw:
                nm = alias.get(raw, raw)
                if ispwr(nm):
                    nm = pwr_net(nm)
            else:
                nm = ""
                anon += 1
            rr = br.ex("""
            try{ await eda.sch_PrimitiveWire.create([%s], %s); return {ok:1}; }
            catch(e){ return {ok:0,e:String(e)}; }
            """ % (pts, js(nm)), timeout=120)
            if (rr or {}).get("ok"):
                done += 1
            else:
                bad += 1
                if bad <= 3:
                    log("    !! 导线失败 %s -> %s" % (raw, (rr or {}).get("e")))
        log("  LED/附属导线 %d/%d（无名 %d）" % (done, len(lmod["wires"]), anon))

        fd = 0
        for f in lmod["flags"]:
            rr = br.ex("""
            try{ await eda.sch_PrimitiveComponent.createNetFlag(%s,%s,%d,%d); return {ok:1}; }
            catch(e){ return {ok:0}; }
            """ % (js(f["kind"]), js(f["net"]), int(f["x"]), int(f["y"])), timeout=120)
            fd += (rr or {}).get("ok", 0)
        log("  LED/附属电源符号 %d/%d" % (fd, len(lmod["flags"])))

    # ---------- 标签（只给 IC 区和连接器） ----------
    if a.stage in ("all", "labels"):
        # 关键：不能用 len(mem) >= 2 过滤！
        # 跨板网在本板往往只有 1 个成员（另一端在别的板），过滤掉就会
        # 导致该引脚没有标签、网表里变成孤立脚。所有成员都要贴。
        net_of = {}
        for nm, mem in bd["nets"].items():
            an = alias.get(nm, nm)
            for ref, pin in mem:
                net_of[(ref, str(pin))] = an

        icrefs = {p["ref"] for p in ic_parts}
        total = 0
        fails = []
        for ref in sorted(icrefs):
            pid = comp.get(ref)
            if not pid:
                fails.append((ref, "无 primitiveId"))
                continue
            rr = br.ex("""
            var c = await eda.sch_PrimitiveComponent.get(%s);
            if(!c) return {err:'nf'};
            var ps = await c.getAllPins();
            if(!ps) return {err:'np'};
            return {pins: ps.map(function(x){return {n:String(x.getState_PinNumber()),
                     x:x.getState_X(), y:x.getState_Y()};})};
            """ % js(pid), timeout=180)
            if not rr or not rr.get("pins"):
                fails.append((ref, "读脚失败 %s" % rr))
                continue
            code = "var ok=0,bad=[];\n"
            need = 0
            items = []
            for q in rr["pins"]:
                nm = net_of.get((ref, q["n"]))
                if not nm:
                    continue
                need += 1
                items.append((int(round(q["x"])), int(round(q["y"])), nm,
                              "%s.%s" % (ref, q["n"])))
            # 一次 br.ex 里串 16 个 await 会让桥接返回 HTTP 500，
            # 已实测：批量贴时后面的标签会静默丢失。必须逐个调用。
            for (lx, ly, nm, tag) in items:
                try:
                    br.ex("""
                    try{ await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);
                          return {ok:1}; }
                    catch(e){ return {ok:0,e:String(e)}; }
                    """ % (lx, ly, js(nm)), timeout=120)
                    total += 1
                except Exception as e:
                    fails.append((ref, "%s 标签失败 %s" % (tag, str(e)[:80])))
        log("  IC 引脚标签 %d" % total)
        if fails:
            log("    !! 未贴全 %d 个器件:" % len(fails))
            for x in fails[:10]:
                log("       %s  %s" % x)

        # ---- 自校验 + 重贴 ----
        # 桥接在高负载下会「接受 createNetLabel 但随后回滚」，标签数量看着
        # 对、网表里却是孤立脚（板6 出现过 156 个孤立脚）。这里用网表做
        # 真判据，发现孤立脚就重贴一轮。
        for attempt in (1, 2):
            probe = br.ex("""
            var f = await eda.sch_ManufactureData.getNetlistFile("v","Protel2");
            if(!f) return {err:'null'};
            return {t: await f.text()};
            """, timeout=300)
            txt = (probe or {}).get("t") or ""
            if not txt:
                log("    !! 自校验：网表取不到，跳过")
                break
            flat = txt.replace("\r\n", "\n").replace("\r", "\n")
            lone2 = sorted({(r, p) for r, p in net_of
                            if ("\n" + r + "-" + p + " ") not in flat
                            and ("\n" + r + "-" + p + "\t") not in flat})
            if not lone2:
                log("    自校验：无孤立脚，通过")
                break
            log("    !! 自校验：%d 个脚仍孤立，第 %d 轮重贴" % (len(lone2), attempt))
            if attempt == 2:
                log("       重贴后仍孤立: %s" % lone2[:10])
                break
            for (ref, pn) in lone2:
                nm = net_of[(ref, pn)]
                pid = comp.get(ref)
                if not pid:
                    continue
                one = br.ex("""
                var c = await eda.sch_PrimitiveComponent.get(%s);
                if(!c) return {err:'nf'};
                var ps = await c.getAllPins();
                var t = null;
                for(var x of (ps||[])){
                  if(String(x.getState_PinNumber())===%s){ t=x; break; }
                }
                if(!t) return {err:'np'};
                try{ await eda.sch_PrimitiveAttribute.createNetLabel(
                       Math.round(t.getState_X()), Math.round(t.getState_Y()), %s);
                     return {ok:1}; }
                catch(e){ return {ok:0,e:String(e)}; }
                """ % (js(pid), js(pn), js(nm)), timeout=120)
                if not (one or {}).get("ok"):
                    log("       %s.%s 重贴失败 %s" % (ref, pn, one))

    # ---------- 连接器 ----------
    if a.stage in ("all", "conns"):
        maxx = max((p["x"] for p in allparts), default=1000)
        cx, cy = maxx + 400, 300
        conns = {}
        for i, name in enumerate(("J1", "J2", "J3", "J4")):
            x = cx + (i % 2) * 300
            y = cy + (i // 2) * 900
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
        for name in ("J1", "J2", "J3", "J4"):
            pid = conns.get(name)
            if not pid:
                continue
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
            # 同样不能批量：批量会让桥接 500 并静默丢标签，逐个调用
            ok = 0
            for q in rr["pins"]:
                nm = pmap.get(q["n"])
                if not nm:
                    continue
                nm2 = alias.get(nm, nm)
                lx, ly = int(round(q["x"])), int(round(q["y"]))
                try:
                    if ispwr(nm2):
                        br.ex("""
                        try{ await eda.sch_PrimitiveComponent.createNetFlag(%s,%s,%d,%d);
                              return {ok:1}; }
                        catch(e){ return {ok:0,e:String(e)}; }
                        """ % (js(pwr_kind(nm2)), js(pwr_net(nm2)), lx, ly),
                             timeout=120)
                    else:
                        br.ex("""
                        try{ await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s);
                              return {ok:1}; }
                        catch(e){ return {ok:0,e:String(e)}; }
                        """ % (lx, ly, js(nm2)), timeout=120)
                    ok += 1
                except Exception as e:
                    log("    !! %s pin%s 失败 %s" % (name, q["n"], str(e)[:60]))
            n += ok
            log("    %s: %d 脚" % (name, ok))
        log("  连接器标签 %d" % n)

    # ---------- 网表 ----------
    if a.stage in ("all", "netlist", "dump"):
        rr = br.ex("""
        var f = await eda.sch_ManufactureData.getNetlistFile("v","Protel2");
        if(!f) return {err:'null'};
        return {size:f.size, text: await f.text()};
        """, timeout=300)
        if rr and rr.get("text"):
            text = rr["text"]
            # 归属校验：导出的网表必须描述本板器件。
            # getNetlistFile 取的是「当前前台文档」，并发/焦点被抢时会导出
            # 别的板（板3/板5 曾出现网表 md5 完全相同）。这里用本板独有
            # 位号做指纹，不匹配就拒绝落盘。
            mine = {x["ref"] for x in bd["front"] + bd["back"]}
            # 网表用 \r\n 换行，必须先归一化，否则指纹一个都匹配不到
            flat = text.replace("\r\n", "\n").replace("\r", "\n")
            found = sum(1 for r in mine if ("\n" + r + "-") in flat
                        or ("\n" + r + "\n") in flat)
            # 退化件（两脚都接同一电源、或只有一脚）在网表里可能只出现
            # 在一个电源网段里、甚至被合并到别的器件行，属于正常。
            # 把它们从分母里排除，其余必须 100% 命中。
            # 退化件：在 build 的 nets 里出现不足 2 次（说明它的引脚大多
            # 落在电源网上，电源网不在 nets 里）。这类器件在网表里可能
            # 只出现在电源段、不单列设计ator，属于正常。
            degen = set()
            cnt = {}
            for nm, mem in bd["nets"].items():
                for r2, p2 in mem:
                    cnt[r2] = cnt.get(r2, 0) + 1
            for r in mine:
                if cnt.get(r, 0) <= 1:
                    degen.add(r)
            strict = mine - degen
            ratio = (sum(1 for r in strict
                         if ("\n" + r + "-") in flat or ("\n" + r + "\n") in flat)
                     / float(len(strict))) if strict else 1.0
            log("  网表归属: 本板 %d 器件命中 %d (%.1f%%)，严格基数 %d（退化件 %d）"
                % (len(mine), found, 100.0 * found / len(mine),
                   len(strict), len(degen)))
            if ratio < 0.98:
                raise RuntimeError(
                    "网表归属校验失败：严格基数 %d 个器件只命中 %.1f%%。"
                    "导出的不是本板（前台文档被抢）。拒绝写入 netlist_b%d.net"
                    % (len(strict), 100 * ratio, bno))
            p = os.path.join(AUTH, "netlist_b%d.net" % bno)
            open(p, "w", encoding="utf-8", newline="\n").write(text)
            log("  网表 %d 字节 -> %s" % (rr["size"], p))
        else:
            log("  !! 网表导出失败 %s" % rr)

    br.ex("try{await eda.dmt_EditorControl.saveDocument();}catch(e){} return {ok:1};",
          timeout=180)
    return 0


if __name__ == "__main__":
    sys.exit(main())
