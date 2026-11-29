#!/usr/bin/env python3
"""B04R PCB 批量摆件：一次 bridge 调用完成 rotation/layer + bbox 中心定位。"""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import br

AUTH = os.path.join(os.path.dirname(HERE), ".work", "auth")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--only", default="", help="只摆这些位号，逗号分隔")
    a = ap.parse_args()
    bno = a.board
    plan = json.load(open(os.path.join(AUTH, "B04R_CONV1_pcb_b%d.json" % bno), encoding="utf-8"))
    parts = {}
    for p in plan["parts"]:
        parts[p["ref"]] = p
    for ref, v in (plan.get("conns") or {}).items():
        parts[ref] = {"ref": ref, "x": v[0], "y": v[1], "rot": 90, "layer": v[2]}
    p = os.path.join(AUTH, "b%d_pcb_list_now.json" % bno)
    s = open(p, encoding="utf-8").read()
    i = s.find("{")
    if i < 0:
        print("list file has no json")
        return 2
    lst = json.JSONDecoder().raw_decode(s[i:])[0]
    comps = (lst.get("result") or lst).get("components") or []
    byref = {c.get("designator"): c for c in comps}
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    if only:
        parts = {k: parts[k] for k in only if k in parts}
    miss = [r for r in parts if r not in byref]
    extra = [] if only else [r for r in byref if r not in parts]
    if miss or extra:
        print("SET MISMATCH miss=%s extra=%s" % (miss[:8], extra[:8]))
        return 2

    items = []
    for ref, p in parts.items():
        c = byref[ref]
        items.append({"id": c["primitiveId"], "ref": ref, "rot": int(p["rot"]),
                      "lay": int(p["layer"]), "x": float(p["x"]), "y": float(p["y"])})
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
    print("bulk placing", len(items), "items ...", flush=True)
    r = br.ex(code, attempts=2, timeout=900) or {}
    out = r.get("out") or []
    bad = [x for x in out if x[1] != "ok"]
    print("bulk done ok=%d bad=%d" % (len(out) - len(bad), len(bad)))
    if bad:
        print("BAD", bad[:10])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
