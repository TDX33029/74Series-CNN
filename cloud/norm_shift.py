#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""负 Y 板（B01/B03-x）坐标归一化：y' = y + H（H=3228.3465）。

用法：
  python cloud/norm_shift.py dump <in.json> <out.json>
  python cloud/norm_shift.py plan <in.json> <out.json>   # 计划回移 y' = y - H
"""
import json
import sys

H = 3228.3465


def shift_dump(d):
    for c in d.get('components') or []:
        for p in c.get('pads') or []:
            p['y'] = float(p['y']) + H
        bb = c.get('bbox') or {}
        if bb:
            bb['minY'] = float(bb['minY']) + H
            bb['maxY'] = float(bb['maxY']) + H
        c['y'] = float(c.get('y') or 0) + H
    o = d.get('outline') or {}
    for pt in o.get('points') or []:
        pt[1] = float(pt[1]) + H
    bb = o.get('bbox') or {}
    if bb:
        bb['minY'] = float(bb['minY']) + H
        bb['maxY'] = float(bb['maxY']) + H
    co = d.get('copper') or {}
    for ln in co.get('lines') or []:
        for k in ('startY', 'endY'):
            if k in ln:
                ln[k] = float(ln[k]) + H
        for k in ('y1', 'y2'):
            if k in ln:
                ln[k] = float(ln[k]) + H
    for v in co.get('vias') or []:
        v['y'] = float(v['y']) + H
    for r in co.get('pours') or []:
        for pt in r.get('points') or []:
            if isinstance(pt, list) and len(pt) > 1:
                pt[1] = float(pt[1]) + H
    return d


def shift_plan(pl):
    for e in pl:
        for ln in e.get('lines') or []:
            ln['Y1'] = float(ln['Y1']) - H
            ln['Y2'] = float(ln['Y2']) - H
        for v in e.get('vias') or []:
            v[1] = float(v[1]) - H
    return pl


def main():
    mode, src, dst = sys.argv[1:4]
    d = json.load(open(src, encoding='utf-8'))
    out = shift_dump(d) if mode == 'dump' else shift_plan(d)
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False)
    print('%s -> %s (%s)' % (src, dst, mode))


if __name__ == '__main__':
    main()
