#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stitch dead pour islands with vias (用户要求：过孔连接孤岛铜皮).

A pour fragments around the signal tracks.  Any fragment that touches no pad and
no via of its net is dead copper: it carries the net name but is electrically
floating, and DRC does not complain because no pad sits on it.

For every such fragment this tool looks for a point that is
  * at least MARGIN mil inside the dead fragment, and
  * inside a fill of the same net on ANOTHER layer that is proven live (it holds
    a pad the DRC does not report unconnected, or an existing via of that net),
and drops one via there: the via joins the fragment to the live plane.

usage: island_vias.py <board> [--dry] [--write]
Output: work/fanout/<board>/plan_islands.json
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pourgeom                                    # noqa: E402
import power_fanout as PF                          # noqa: E402  (shared geometry)

POWER = ('GND', '+5V', '+VLED')
MARGIN = 22.0
MIN_AREA = 400.0        # ignore slivers; a 20x20 mil scrap is not worth a via


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def load_board(name):
    for mp in ('work/campaign_manifest.json',
               '.work_b04r_all_20261202/manifest_route.json'):
        try:
            man = json.load(open(mp, encoding='utf-8'))
        except Exception:
            continue
        for b in man:
            if b['pcb_name'] == name:
                return b
    raise SystemExit('board not found: ' + name)


def mesh(fill, step=15.0, margin=MARGIN):
    """Interior sample points of one fill (inside by >= margin)."""
    x0, y0, x1, y1 = fill['bbox']
    out = []
    y = y0 + step / 2
    while y < y1:
        x = x0 + step / 2
        while x < x1:
            if pourgeom.interior([fill], x, y, margin, samples=8):
                out.append((round(x, 2), round(y, 2)))
                break
            x += step
        y += step
    return out


def main():
    name = sys.argv[1]
    dry = '--dry' in sys.argv
    b = load_board(name)
    base = os.path.join('work', 'pours', name)
    poured = pourgeom.load(os.path.join(base, 'poured.json'))
    dump = jl(b['dump'])

    # full obstacle set: a stitched via must clear every pad, track and via, or
    # DRC reports TH Pad->Via / Track->Hole on it (the first island pass had no
    # clearance test at all and produced 38 errors on B10A-4)
    _b, pads, tracks, vias = PF.build(name)
    drc = jl(os.path.join(base, 'drc.json'))
    dead_pads = set()

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            if n.get('errorType') == 'Connection Error':
                e = n.get('explanation', {}).get('errData', {})
                pos = e.get('position') or {}
                dead_pads.add((e.get('net'), round(float(pos.get('x', 0)) * 10, 0),
                               round(float(pos.get('y', 0)) * 10, 0)))
            for v in n.values():
                walk(v)
    walk(drc.get('result') or {})

    # a fill is live when it holds a pad that is NOT reported unconnected, or a via
    live = {}
    for (net, layer), fills in poured.items():
        if net not in POWER:
            continue
        for f in fills:
            ok = any(pourgeom.contains(f, p['x'], p['y']) and
                     (p['net'], round(p['x'], 0), round(p['y'], 0)) not in dead_pads
                     for p in pads if p['net'] == net and p['layer'] in (layer, 12))
            if not ok:
                ok = any(pourgeom.contains(f, v['x'], v['y'])
                         for v in vias if v['net'] == net)
            if ok:
                live.setdefault(net, {}).setdefault(layer, []).append(f)

    plan = []
    for (net, layer), fills in sorted(poured.items()):
        if net not in POWER:
            continue
        others = [(l2, fs) for l2, fs in (live.get(net) or {}).items() if l2 != layer]
        for f in fills:
            if f['area'] < MIN_AREA:
                continue
            mine = live.get(net, {}).get(layer) or []
            if any(g is f for g in mine):
                continue        # this fragment is already on the net
            if any(pourgeom.contains(f, v['x'], v['y'])
                   for v in vias if v['net'] == net):
                continue        # an existing via already stitches it
            hit = None
            for (x, y) in mesh(f):
                if PF.via_slack(x, y, net, pads, tracks, vias) < 5.0:
                    continue
                if any(pourgeom.contains(g, x, y) for _l, fs in others for g in fs):
                    hit = (x, y)
                    break
            if hit:
                plan.append(dict(net=net, layer=layer, x=hit[0], y=hit[1],
                                 area=round(f['area'], 1), via=True))
                continue
            # no layer above/below reaches this fragment: bridge it on its own
            # layer to the nearest live copper with a short track instead
            same = live.get(net, {}).get(layer) or []
            bridge = None
            if same:
                starts = mesh(f)
                cands = []
                for _l, fs in [(layer, same)]:
                    for g in fs:
                        for (bx, by) in mesh(g, step=25.0, margin=25.0)[:40]:
                            cands.append((bx, by))
                for (sx, sy) in starts[:60]:
                    near = sorted(cands, key=lambda c: (c[0] - sx) ** 2 + (c[1] - sy) ** 2)[:6]
                    for (bx, by) in near:
                        path, _sl = PF.stub_path(sx, sy, bx, by, PF.LIDX[layer], net,
                                                 pads, tracks, vias)
                        if path:
                            bridge = (sx, sy, path)
                            break
                    if bridge:
                        break
            if bridge:
                sx, sy, path = bridge
                plan.append(dict(net=net, layer=layer, x=sx, y=sy, bridge=path,
                                 area=round(f['area'], 1), via=False))
            else:
                plan.append(dict(net=net, layer=layer, x=None, y=None,
                                 area=round(f['area'], 1),
                                 reason='no live copper on another layer or beside it'))

    ok = [p for p in plan if p['x'] is not None]
    bad = [p for p in plan if p['x'] is None]
    nv = sum(1 for p in ok if p.get('via'))
    print(f'{name}: dead islands {len(plan)}  via-stitch {nv}  track-bridge '
          f'{len(ok) - nv}  unstitchable {len(bad)}')
    for p in plan[:20]:
        print('  ', p)
    os.makedirs(os.path.join('work', 'fanout', name), exist_ok=True)
    out = os.path.join('work', 'fanout', name, 'plan_islands.json')
    if not dry:
        json.dump(plan, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', out)


if __name__ == '__main__':
    main()
