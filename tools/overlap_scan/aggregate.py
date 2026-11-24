#!/usr/bin/env python3
"""离线汇总：从 tools/overlap_scan/data/*_dump.json 重算全部板的芯片重叠/占用冲突。

用法: python -I tools/overlap_scan/aggregate.py
输出: tools/overlap_scan/report_all.json
"""
import glob
import json
import os
import re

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


def box(des, layer, x, y, w, h, extra=None):
    d = {'des': des, 'layer': layer, 'x': x, 'y': y,
         'w': round(w, 2), 'h': round(h, 2),
         'minX': x - w / 2, 'maxX': x + w / 2,
         'minY': y - h / 2, 'maxY': y + h / 2}
    if extra:
        d.update(extra)
    return d


def ov(a, b):
    ox = min(a['maxX'], b['maxX']) - max(a['minX'], b['minX'])
    oy = min(a['maxY'], b['maxY']) - max(a['minY'], b['minY'])
    return ox, oy


def main():
    dev_map = json.load(open(os.path.join(HERE, 'device_size_map.json'),
                             encoding='utf-8'))
    report = {'boards': []}
    for path in sorted(glob.glob(os.path.join(DATA, '*_dump.json'))):
        name = os.path.basename(path).replace('_dump.json', '')
        d = json.load(open(path, encoding='utf-8'))
        comps = d.get('components') or []
        chips, others = [], []
        unmeasured = []
        for c in comps:
            des = str(c.get('designator') or '')
            l = c.get('layer')
            x, y = c.get('x'), c.get('y')
            if x is None or y is None:
                continue
            if des.startswith('U'):
                info = dev_map.get(c.get('device'))
                if not info:
                    unmeasured.append(des)
                    continue
                L = info.get('bodyL') or info['sx']
                Wd = info.get('bodyW') or info['sy']
                w, h = rot_wh(c.get('rotation'), L, Wd)
                chips.append(box(des, l, x, y, w, h, {
                    'device': c.get('device'), 'rot': c.get('rotation'),
                    'area': round(w * h, 1),
                    'volProxy': round(w * h, 1)}))
            else:
                # 非芯片用焊盘外接矩形，退化用 bbox
                pads = c.get('pads') or []
                if pads:
                    xs = [p['x'] for p in pads]
                    ys = [p['y'] for p in pads]
                    pw = max(p.get('width') or 0 for p in pads)
                    ph = max(p.get('height') or 0 for p in pads)
                    x0, x1 = min(xs) - pw / 2, max(xs) + pw / 2
                    y0, y1 = min(ys) - ph / 2, max(ys) + ph / 2
                    others.append(box(des, l, (x0 + x1) / 2, (y0 + y1) / 2,
                                      x1 - x0, y1 - y0, {'device': c.get('device')}))
                elif c.get('bbox'):
                    b = c['bbox']
                    others.append(box(des, l, (b['minX'] + b['maxX']) / 2,
                                      (b['minY'] + b['maxY']) / 2,
                                      b['maxX'] - b['minX'], b['maxY'] - b['minY'],
                                      {'device': c.get('device')}))
        pairs = []
        for i in range(len(chips)):
            for j in range(i + 1, len(chips)):
                a, b = chips[i], chips[j]
                if a['layer'] != b['layer']:
                    continue
                ox, oy = ov(a, b)
                if ox > 0.5 and oy > 0.5:
                    pairs.append({'a': a['des'], 'b': b['des'],
                                  'layer': a['layer'],
                                  'ox': round(ox, 1), 'oy': round(oy, 1),
                                  'area': round(ox * oy, 1),
                                  'aDev': a['device'], 'bDev': b['device']})
        chip_other = []
        for a in chips:
            for b in others:
                if a['layer'] != b['layer']:
                    continue
                ox, oy = ov(a, b)
                if ox > 0.5 and oy > 0.5:
                    chip_other.append({'chip': a['des'], 'part': b['des'],
                                       'partDev': b.get('device'),
                                       'ox': round(ox, 1), 'oy': round(oy, 1),
                                       'area': round(ox * oy, 1)})
        rec = {
            'name': name, 'uuid': d.get('project', {}).get('uuid') if isinstance(d.get('project'), dict) else None,
            'components': len(comps), 'chips': len(chips),
            'chipsUnmeasured': unmeasured,
            'chipOverlaps': sorted(pairs, key=lambda z: -z['area']),
            'chipOtherOverlaps': sorted(chip_other, key=lambda z: -z['area']),
            'ok': not pairs,
            'chipBoxes': chips,
        }
        report['boards'].append(rec)
    json.dump(report, open(os.path.join(HERE, 'report_all.json'), 'w',
                           encoding='utf-8'), ensure_ascii=False, indent=1)
    bad = [b for b in report['boards'] if b['chipOverlaps']]
    print(f'boards={len(report["boards"])} withOverlap={len(bad)}')
    for b in report['boards']:
        print(f'  {"FAIL" if b["chipOverlaps"] else "PASS"} {b["name"]:8s} '
              f'chips={b["chips"]:3d} pairs={len(b["chipOverlaps"]):2d} '
              f'chipOther={len(b["chipOtherOverlaps"]):3d} '
              f'unmeasured={len(b["chipsUnmeasured"])}')
    print('\noverlap boards detail:')
    for b in bad:
        print(f'--- {b["name"]} ({len(b["chipOverlaps"])} pairs) ---')
        for q in b['chipOverlaps']:
            print(f'  {q["a"]:7s} x {q["b"]:7s} L{q["layer"]} '
                  f'ov {q["ox"]}x{q["oy"]} area {q["area"]}')


if __name__ == '__main__':
    main()
