#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Connect the power pads the pour cannot reach: stub + via, exact clearances.

A pour only connects copper on its own layer, so an SMD pad on a layer that
carries a different rail stays unconnected no matter how the planes are drawn;
and DRC reports "No Connection" for every copper island of the net, so one
isolated island shows up as several unconnected objects.

For each unconnected power object (the DRC list is authoritative) this tool
searches for a via site 45..400 mil away that
  * clears every other-net pad, track and via with the real rules
    (via 24/12 -> 5.98 to pads and tracks, 4.02 track<->track), and
  * sits in open copper (>= OPEN_MIN mil of slack), because the pour is solid
    there and therefore part of the plane's main body, not a void island.
The stub is a 6-mil track on the pad's own layer.

usage: power_fanout.py <board> [--max-r 400] [--dry]
Output: work/fanout/<board>/plan_fanout.json  (nets: GND, +5V, +VLED only)
"""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geom2 import point_rect, point_seg, seg_rect, seg_seg   # noqa: E402
import pourgeom                                              # noqa: E402

TRACK_W = 6.0
VIA_R = 24.02 / 2.0
PAD_CLR = 5.98
TRACK_CLR = 4.02
VIA_CLR = 5.98
MIN_R, MAX_R = 45.0, 400.0
OPEN_MIN = 10.0           # open-copper slack wanted around the via
SAFETY = 1.2              # extra mil against editor rounding / merge snap
DRC_UNIT = 10.0           # K54: DRC JSON positions are 10-mil units
LIDX = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5, 12: 0}
LAYER_ID = (1, 2, 15, 16, 17, 18)   # plan index -> EasyEDA layer id
POWER = ('GND', '+5V', '+VLED')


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


def build(name):
    b = load_board(name)
    dump = jl(b['dump'])
    plan = jl(os.path.join(b['outdir'], 'plan_final.json'))
    pads = []
    for c in dump['components']:
        for p in c.get('pads') or []:
            if not p.get('net'):
                continue
            w = p.get('width') or 0.0
            h = p.get('height') or 0.0
            pads.append(dict(net=p['net'], layer=p['layer'], x=p['x'], y=p['y'], w=w, h=h,
                             box=(p['x'] - w / 2, p['y'] - h / 2,
                                  p['x'] + w / 2, p['y'] + h / 2)))
    tracks = []
    vias = []
    # The BOARD's copper is authoritative: `pcb track-list --precise` is what the
    # editor will collide with.  plan_final.json differs from it by whatever the
    # editor merged or snapped, and that 0.6-mil difference is exactly how a via
    # ended up 5.36 mil from a signal track (need 5.98).
    tp = os.path.join('work', 'pours', name, 'tracks.json')
    if os.path.exists(tp):
        try:
            for t in jl(tp)['result']['lines']:
                tracks.append(dict(net=t.get('net') or '', layer=LIDX.get(t['layer'], 0),
                                   half=(t.get('lineWidth') or 6.0) / 2.0,
                                   seg=(t['startX'], t['startY'], t['endX'], t['endY'])))
        except Exception as e:
            print('  track-list unreadable:', e)
    if not tracks:
        for e in plan:
            half = (e.get('width') or 6.0) / 2.0
            for s in e.get('lines') or []:
                tracks.append(dict(net=e['net'], layer=s['Layer'], half=half,
                                   seg=(s['X1'], s['Y1'], s['X2'], s['Y2'])))
    for e in plan:
        for v in e.get('vias') or []:
            vias.append(dict(net=e['net'], x=v[0], y=v[1]))
    # spots DRC rejected before (power_clean.py); never place copper there again
    bp = os.path.join('work', 'pours', name, 'blocked.json')
    if os.path.exists(bp):
        try:
            for x in jl(bp):
                vias.append(dict(net='', x=x['x'], y=x['y']))
        except Exception as e:
            print('  blocked.json unreadable:', e)
    # every via already on the board (two holes may not overlap, even on one net)
    vp = os.path.join('work', 'pours', name, 'vias.json')
    if os.path.exists(vp):
        try:
            d = jl(vp)
            for v in (d.get('result') or {}).get('vias') or []:
                vias.append(dict(net=v.get('net') or '', x=v['x'], y=v['y']))
        except Exception as e:
            print('  via-list unreadable:', e)
    return b, pads, tracks, vias


def targets_of(name, pads):
    dpath = os.path.join('work', 'pours', name, 'drc.json')
    out = []
    if os.path.exists(dpath):
        try:
            d = jl(dpath)
            rows = []

            def walk(n):
                if isinstance(n, list):
                    for x in n:
                        walk(x)
                elif isinstance(n, dict):
                    if n.get('errorType') == 'Connection Error':
                        rows.append(n)
                    for v in n.values():
                        walk(v)
            walk(d.get('result') or {})
            seen = set()
            for r in rows:
                e = r.get('explanation', {}).get('errData', {})
                net = e.get('net')
                if net not in POWER:
                    continue
                gid = e.get('globalIndex')
                if gid in seen:
                    continue
                seen.add(gid)
                pos = e.get('position') or {}
                lays = e.get('layerIds') or [1]
                x = float(pos.get('x', 0)) * DRC_UNIT
                y = float(pos.get('y', 0)) * DRC_UNIT
                if lays[0] == 12:                       # a TH pad / via: pick the plane's layer
                    out.append((net, x, y, None))
                else:
                    out.append((net, x, y, LIDX.get(lays[0], 0)))
        except Exception as ex:
            print('  drc unreadable:', ex)
    if not out:
        for p in pads:
            if p['net'] in POWER:
                out.append((p['net'], p['x'], p['y'], LIDX.get(p['layer'], 0)))
    return out


def via_slack(vx, vy, net, pads, tracks, vias):
    best = 1e18
    for p in pads:
        if p['net'] == net:
            continue
        d = point_rect(vx, vy, p['box']) - VIA_R - PAD_CLR - SAFETY
        if d < best:
            best = d
            if best < 0:
                return best
    for t in tracks:
        if t['net'] == net:
            continue
        d = point_seg(vx, vy, *t['seg']) - VIA_R - t['half'] - VIA_CLR - SAFETY
        if d < best:
            best = d
            if best < 0:
                return best
    # drill-to-drill spacing applies between holes of ANY net (two same-net
    # vias 3.5 mil apart were reported as Other Spacing in B10A-4)
    for v in vias:
        d = math.hypot(vx - v['x'], vy - v['y']) - 2 * VIA_R - VIA_CLR - 6.0 - SAFETY
        if d < best:
            best = d
            if best < 0:
                return best
    return best


def stub_slack(px, py, vx, vy, lay, net, pads, tracks, vias=None):
    best = 1e18
    half = TRACK_W / 2.0
    # lay is a PLAN index (0..5); a pad stores the EasyEDA layer id.  Comparing
    # the two directly skipped every bottom-layer pad, which is how eight +VLED
    # stubs ran over their neighbouring R pads.
    lid = LAYER_ID[lay] if 0 <= lay < 6 else 1
    for p in pads:
        if p['net'] == net:
            continue
        if p['layer'] not in (lid, 12):
            continue
        d = seg_rect(px, py, vx, vy, p['box']) - half - PAD_CLR - SAFETY
        if d < best:
            best = d
            if best < 0:
                return best
    for t in tracks:
        if t['net'] == net:
            continue
        if t['layer'] != lay:
            continue
        d = seg_seg(px, py, vx, vy, *t['seg']) - half - t['half'] - TRACK_CLR - SAFETY
        if d < best:
            best = d
            if best < 0:
                return best
    # a stub that runs over another net's via shorts to its barrel on every layer
    for v in vias or []:
        if v['net'] == net:
            continue
        d = point_seg(v['x'], v['y'], px, py, vx, vy) - VIA_R - half - PAD_CLR - SAFETY
        if d < best:
            best = d
            if best < 0:
                return best
    return best


def plane_fills(name, pads, targets):
    """Pour copper of each net that certainly belongs to the plane's main body.

    A fill counts as main body when it holds at least one same-net pad that the
    DRC does NOT report unconnected (that pad proves the fill is on the net), or
    when it is the biggest fill of that layer.  A via placed inside such a fill
    touches plane copper, not a void -- this is what the earlier "openness"
    heuristic could not guarantee.
    """
    path = os.path.join('work', 'pours', name, 'poured.json')
    if not os.path.exists(path):
        return None, {}
    poured = pourgeom.load(path)
    dead = {(round(x, 1), round(y, 1)) for _, x, y, _l in targets}
    main = {}
    for (net, layer), fills in poured.items():
        if net not in POWER:
            continue
        live = [p for p in pads
                if p['net'] == net and p['layer'] in (layer, 12)
                and (round(p['x'], 1), round(p['y'], 1)) not in dead]
        keep = []
        for f in fills:
            if any(pourgeom.contains(f, p['x'], p['y']) for p in live):
                keep.append(f)
        if fills:
            keep.append(max(fills, key=lambda f: f['area']))
        main.setdefault(net, []).extend(keep)
    return poured, main


def stub_path(px, py, vx, vy, lay, net, pads, tracks, vias=None):
    """Cheapest legal pad->via path: straight, else an L or a 45-degree elbow.

    In the dense right corridor the straight stub is blocked by the neighbouring
    resistor pad; a two-leg path often slips between the pads instead of leaving
    the pad unconnected (F2 allows a bend, and a bend is normal PCB practice).
    """
    mx, my = (px + vx) / 2.0, (py + vy) / 2.0
    cands = [[(px, py, vx, vy)],
             [(px, py, vx, py), (vx, py, vx, vy)],
             [(px, py, px, vy), (px, vy, vx, vy)],
             [(px, py, mx, py), (mx, py, mx, my), (mx, my, vx, vy)],
             [(px, py, px, my), (px, my, mx, my), (mx, my, vx, vy)]]
    for path in cands:
        worst = 1e18
        ok = True
        for a, b, c, d in path:
            if abs(a - c) < 0.01 and abs(b - d) < 0.01:
                continue
            s = stub_slack(a, b, c, d, lay, net, pads, tracks, vias)
            if s < 0.5:
                ok = False
                break
            worst = min(worst, s)
        if ok and worst < 1e18:
            return path, worst
    return None, None


def main():
    name = sys.argv[1]
    max_r = float(sys.argv[sys.argv.index('--max-r') + 1]) if '--max-r' in sys.argv else MAX_R
    dry = '--dry' in sys.argv
    b, pads, tracks, vias = build(name)
    outdir = os.path.join('work', 'fanout', name)
    os.makedirs(outdir, exist_ok=True)
    targets = targets_of(name, pads)
    poured, main = plane_fills(name, pads, targets)
    print(f'{name}: {len(targets)} power objects to fan out'
          + ('' if poured is None else
             ' (pour-aware: ' + ', '.join(f'{k}:{len(v)}fills' for k, v in main.items()) + ')'),
          flush=True)

    lines_by_net, vias_by_net = {}, {}
    fail = []
    taken = []
    for net, px, py, lay in targets:
        if lay is None:            # TH pad / via: any plane layer works, use the pad's own
            lay = 0
        best = None
        mf = main.get(net) or []
        # 0) via-in-pad: the pad centre is the one point where a via needs no
        #    stub at all, and the plane on the inner layers is usually solid
        #    right there (only the pad's own outer layer is carved away).
        if lay is not None and mf and via_slack(px, py, net, pads, tracks, vias) >= 0.5                 and pourgeom.interior(mf, px, py, 6.0, samples=6):
            best = (0.0, px, py, 30.0, [])
        # pass 0: land the via inside the plane's main copper
        passes = []
        if mf and best is None:
            # a via 1 mil inside a pour edge is still a void: demand real depth
            passes += [('plane', 5.0, 35.0), ('plane', 5.0, 20.0),
                       ('plane', 5.0, 8.0)]
        passes += [('slack', OPEN_MIN, 0.0), ('slack', 4.0, 0.0), ('slack', 0.0, 0.0)]
        for mode, need, depth in (passes if best is None else []):
            for ri in range(int(MIN_R), int(max_r) + 1, 5):
                for k in range(24):
                    ang = k * math.pi / 12
                    vx, vy = px + ri * math.cos(ang), py + ri * math.sin(ang)
                    if not (60 < vx < 3880 and 60 < vy < 3170):
                        continue
                    s = via_slack(vx, vy, net, pads, tracks, vias)
                    if s < need:
                        continue
                    if mode == 'plane' and not pourgeom.interior(mf, vx, vy, depth,
                                                                 samples=8):
                        continue
                    path, s2 = stub_path(px, py, vx, vy, lay, net, pads,
                                         tracks, vias)
                    if path is None:
                        continue
                    best = (ri, vx, vy, min(s, 40.0), path)
                    break
                if best:
                    break
            if best:
                break
        if not best:
            fail.append(dict(net=net, x=px, y=py, layer=lay))
            continue
        ri, vx, vy, open_, path = best
        for a, b, c, d in (path or []):
            if abs(a - c) < 0.01 and abs(b - d) < 0.01:
                continue
            lines_by_net.setdefault(net, []).append(
                dict(Layer=lay, X1=round(a, 2), Y1=round(b, 2),
                     X2=round(c, 2), Y2=round(d, 2)))
        vias_by_net.setdefault(net, []).append([round(vx, 2), round(vy, 2)])
        vias.append(dict(net=net, x=vx, y=vy))      # later targets must clear it
        taken.append((net, vx, vy, round(open_, 1)))
        print(f'   {net} ({px:.1f},{py:.1f}) L{lay} -> via ({vx:.1f},{vy:.1f}) '
              f'{"in-pad" if not path else "r=%.0f" % ri} open={open_:.1f}', flush=True)

    plan_out = []
    for net in POWER:
        if net in lines_by_net:
            plan_out.append(dict(net=net, width=TRACK_W, lines=lines_by_net[net],
                                 vias=vias_by_net.get(net) or [], failed=False))
    print(f'  stubs ok={sum(len(v) for v in lines_by_net.values())} fail={len(fail)}',
          flush=True)
    if dry:
        return
    json.dump(plan_out, open(os.path.join(outdir, 'plan_fanout.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False)
    json.dump(fail, open(os.path.join(outdir, 'fanout_fail.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
