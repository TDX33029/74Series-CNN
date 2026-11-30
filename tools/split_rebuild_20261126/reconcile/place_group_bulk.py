#!/usr/bin/env python3
"""一组板 PCB 批量落地（官方桥一次调用完成 rot/layer + bbox 中心定位）。

为什么不用 pcb_land2 的逐件 CLI：
  2026-11-30 实测 B05A-1：pcb import-changes 把 115 件堆成板外网格
  （x 最大 15874、y 为负），随后逐件 `pcb modify --center` 队列被拖死，
  只有 5/111 定位成功。官方桥的批量写一次就能完成全部，且 B04R 已验证。

连接器目标（B3 / K45）：
  J1 L1 上：bbox 中心 y = 2993
  J2 L2 上：y = 2993 + 59.762
  J3 L1 下：y = 235.3465 - 59.762
  J4 L2 下：y = 235.3465
  普通器件：bbox 中心 = pcb_bN.json 的 x/y。

用法：
  python -I reconcile/place_group_bulk.py --group B05 --board 1
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
sys.path.insert(0, HERE)
import br  # noqa: E402

CONN_HALF_OFF = 29.881


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def log(s):
    print(s, flush=True)


def cur_window():
    r = subprocess.run(["easyeda", "health"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       env=dict(os.environ, MSYS_NO_PATHCONV="1"), timeout=120)
    out = (r.stdout or "") + (r.stderr or "")
    i = out.find("{")
    if i >= 0:
        try:
            d = json.JSONDecoder().raw_decode(out[i:])[0]
            ws = (((d.get("found") or {}).get("raw") or {}).get("windows") or [])
            for w in ws:
                if w.get("windowId"):
                    return w["windowId"]
        except Exception:
            pass
    import re
    m = re.search(r"Connected now:\s*([0-9a-f-]{36})", out)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, required=True)
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    g = next(k for k in sp if k.upper().startswith(a.group.upper()))
    rec = sp[g]["boards"]
    key = next(k for k in rec if k.endswith("-%d_%s" % (a.board, g.split("A_")[1])) or
               k.endswith("-%d" % a.board))
    doc = rec[key]["p"]
    plan = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (g, a.board)))
    parts = {p["ref"]: p for p in plan["parts"]}
    conns = plan.get("conns") or {}
    for ref, v in conns.items():
        parts.setdefault(ref, {"ref": ref, "x": v[0], "y": v[1],
                               "rot": 0, "layer": v[2], "kind": "CONN"})

    win = cur_window()
    if not win:
        log("!! 没有连接窗口")
        return 2
    lp = os.path.join(AUTH, "%s_b%d_list.json" % (g, a.board))
    r = subprocess.run(["easyeda", "pcb", "list", "--window", win,
                        "--doc", doc, "--include-bbox"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, MSYS_NO_PATHCONV="1"), timeout=600)
    out = (r.stdout or "") + (r.stderr or "")
    i = out.find("{")
    if i < 0:
        log("!! pcb list 无 JSON: " + out[-200:])
        return 2
    d = json.JSONDecoder().raw_decode(out[i:])[0]
    open(lp, "w", encoding="utf-8").write(out)
    comps = (d.get("result") or d).get("components") or []
    byref = {c.get("designator"): c for c in comps}
    log("%s 板%d PCB=%d 计划=%d" % (g, a.board, len(comps), len(parts)))

    items = []
    for ref, p in parts.items():
        c = byref.get(ref)
        if not c:
            log("  !! 缺件 %s" % ref)
            continue
        tx, ty = float(p["x"]), float(p["y"])
        if ref in conns:
            lay = int(conns[ref][2])
            bottom = ref in ("J3", "J4")
            ty += (2.0 * CONN_HALF_OFF if lay == 2 else 0.0)
            ty -= (2.0 * CONN_HALF_OFF if bottom else 0.0)
        items.append({"id": c["primitiveId"], "ref": ref,
                      "rot": int(p.get("rot") or 0), "lay": int(p["layer"]),
                      "x": tx, "y": ty})

    code = """
    var items = %s;
    var out = [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      try {
        var c = await eda.pcb_PrimitiveComponent.get(it.id);
        if (!c) { out.push([it.ref, 'nf']); continue; }
        var a = c.toAsync();
        if ((c.getState_Rotation() || 0) %% 360 !== it.rot %% 360) a.setState_Rotation(it.rot);
        if ((c.getState_Layer() || 1) !== it.lay) a.setState_Layer(it.lay);
        await a.done();
        var c2 = await eda.pcb_PrimitiveComponent.get(it.id);
        if (!c2) { out.push([it.ref, 'nf2']); continue; }
        var bb = await eda.pcb_Primitive.getPrimitivesBBox([it.id]);
        if (!bb) { out.push([it.ref, 'nobbox']); continue; }
        var cx = (bb.minX + bb.maxX) / 2;
        var cy = (bb.minY + bb.maxY) / 2;
        var ax = c2.getState_X();
        var ay = c2.getState_Y();
        var a2 = c2.toAsync();
        a2.setState_X(it.x - (cx - ax));
        a2.setState_Y(it.y - (cy - ay));
        await a2.done();
        out.push([it.ref, 'ok']);
      } catch (e) {
        out.push([it.ref, 'err:' + String(e).slice(0, 60)]);
      }
    }
    return {out: out};
    """ % json.dumps(items, ensure_ascii=False)
    log("批量摆放 %d 件 ..." % len(items))
    res = None
    for attempt in range(3):
        try:
            res = br.ex_raw(code, win, timeout=1200)
            if res and res.get("success"):
                res = res.get("result")
                break
            log("  桥返回失败: " + str(res)[:200])
        except Exception as e:
            log("  桥异常: " + str(e)[:200])
        time.sleep(3)
    if not res:
        return 1
    done = res.get("out") or []
    bad = [x for x in done if x[1] != "ok"]
    log("批量完成 ok=%d bad=%d" % (len(done) - len(bad), len(bad)))
    if bad:
        log("BAD " + str(bad[:10]))
        return 1
    subprocess.run(["easyeda", "doc", "reload", "--window", win, "--doc", doc],
                   capture_output=True, text=True, encoding="utf-8",
                   errors="replace", env=dict(os.environ, MSYS_NO_PATHCONV="1"),
                   timeout=900)
    log("已 reload，下一步用 accept_landed.py / pcb_verify_independent.py 复核")
    return 0


if __name__ == "__main__":
    sys.exit(main())
