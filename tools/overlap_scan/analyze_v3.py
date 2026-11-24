#!/usr/bin/env python3
"""以焊盘外接中心为芯片本体中心，重算全部板芯片重叠并输出列结构。

用法: python -I tools/overlap_scan/analyze_v3.py [--boards PCB28,PCB107,PCB88]
输出:
  tools/overlap_scan/report_v3.json
  stdout: 每板列结构（含列内间隙）
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
MM2MIL = 39.3700787


def body_from_footprint(fp):
    if not fp:
        return None
    ml = re.search(r'(?:^|[-_])L(\d+(?:\.\d+)?)', fp)
    mw = re.search(r'(?:^|[-_])W(\d+(?:\.\d+)?)', fp)
    if not ml or not mw:
        return None
    return round(float(ml.group(1)) * MM2MIL, 2), round(float(mw.group(1)) * MM2MIL, 2)


def rot_wh(rot, sx, sy):
    r = int(round(rot or 0)) % 360
    return (sy, sx) if r in (90, 270) else (sx, sy)


def chip_box(c, dev_map):
    info = dev_map.get(c.get('device'))
    if not info:
        return None
    L = info.get('bodyL') or info['sx']
    Wd = info.get('bodyW') or info['sy']
    pads = [p for p in (c.get('pads') or []) if p.get('x') is not None]
    if pads:
        cx = (min(p['x'] - p['width'] / 2 for p in pads)
              + max(p['x'] + p['width'] / 2 for p in pads)) / 2
        cy = (min(p['y'] - p['height'] / 2 for p in pads)
              + max(p['y'] + p['height'] / 2 for p in pads)) / 2
    else:
        cx, cy = c['x'], c['y']
    w, h = rot_wh(c.get('rotation'), L, Wd)
    return {'des': c['designator'], 'device': c.get('device'),
            'layer': c.get('layer'), 'anchorX': c['x'], 'anchorY': c['y'],
            'cx': round(cx, 2), 'cy': round(cy, 2),
            'rot': c.get('rotation'), 'w': round(w, 2), 'h': round(h, 2),
            'area': round(w * h, 1),
            'volMsg': f'{L}x{Wd}',
            'minX': cx - w / 2, 'maxX': cx + w / 2,
            'minY': cy - h / 2, 'maxY': cy + h / 2}


def clusters(vals, tol):
    vals = sorted(vals)
    out = []
    for v in vals:
        if out and abs(v - out[-1][-1]) <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def main():
    args = sys.argv[1:]
    only = None
    if '--boards' in args:
        only = {x.strip() for x in args[args.index('--boards') + 1].split(',')}
    dev_map = json.load(open(os.path.join(HERE, 'device_size_map.json'),
                             encoding='utf-8'))
    report = {'boards': []}
    for path in sorted(glob.glob(os.path.join(DATA, '*_dump.json'))):
        name = os.path.basename(path).replace('_dump.json', '')
        if only and name not in only:
            continue
        d = json.load(open(path, encoding='utf-8'))
        comps = d.get('components') or []
        boxes = []
        for c in comps:
            if not str(c.get('designator', '')).startswith('U'):
                continue
            b = chip_box(c, dev_map)
            if b:
                boxes.append(b)
        pairs = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a['layer'] != b['layer']:
                    continue
                ox = min(a['maxX'], b['maxX']) - max(a['minX'], b['minX'])
                oy = min(a['maxY'], b['maxY']) - max(a['minY'], b['minY'])
                if ox > 0.5 and oy > 0.5:
                    pairs.append({'a': a['des'], 'b': b['des'],
                                  'layer': a['layer'],
                                  'ox': round(ox, 1), 'oy': round(oy, 1),
                                  'area': round(ox * oy, 1),
                                  'aDev': a['device'], 'bDev': b['device']})
        rec = {'name': name, 'chips': len(boxes),
               'chipOverlaps': sorted(pairs, key=lambda z: -z['area']),
               'chipBoxes': boxes,
               'outline': d.get('outline')}
        report['boards'].append(rec)
    json.dump(report, open(os.path.join(HERE, 'report_v3.json'), 'w',
                           encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'boards={len(report["boards"])} '
          f'withOverlap={sum(1 for b in report["boards"] if b["chipOverlaps"])}')
    for b in report['boards']:
        print(f'  {"FAIL" if b["chipOverlaps"] else "PASS"} {b["name"]:8s} '
              f'chips={b["chips"]:3d} pairs={len(b["chipOverlaps"])}')
        for q in b['chipOverlaps'][:6]:
            print(f'      {q["a"]} x {q["b"]} ov {q["ox"]}x{q["oy"]}')


if __name__ == '__main__':
    main()
