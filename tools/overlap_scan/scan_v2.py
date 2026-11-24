#!/usr/bin/env python3
"""全工程 PCB 芯片重叠扫描（真几何）。

芯片物理占位 = 3D 模型尺寸 (mil) 按器件旋转后的 AABB。
数据来源（全部 typed 只读）:
  easyeda pcb dump  -> 器件 x/y/rotation/layer/device/pads/bbox
  easyeda pcb 3d models -> designator -> footprint + 3D 模型 size(mil)（按需，device 未缓存时读）

用法:
  python -I tools/overlap_scan/scan_v2.py [--boards A,B] [--force-dump] [--sleep 1.2]

输出:
  tools/overlap_scan/data/<board>_dump.json
  tools/overlap_scan/data/<board>_3d.json (按需)
  tools/overlap_scan/device_size_map.json
  tools/overlap_scan/report_v2.json
"""
import json
import os
import re
import subprocess
import sys
import time

MM2MIL = 39.3700787


def body_from_footprint(fp):
    """从封装名解析本体尺寸 L/W（mm）→ mil。返回 (L_mil, W_mil) 或 None。

    样例: PDIP-20_L25.4-W6.4-P2.54-LS7.6-BL -> (1000.0, 252.0)
    L 是本体长度，W 是本体宽度（LS 是引脚跨距，不是本体）。
    """
    if not fp:
        return None
    ml = re.search(r'(?:^|[-_])L(\d+(?:\.\d+)?)', fp)
    mw = re.search(r'(?:^|[-_])W(\d+(?:\.\d+)?)', fp)
    if not ml or not mw:
        return None
    L = float(ml.group(1)) * MM2MIL
    W = float(mw.group(1)) * MM2MIL
    if L <= 0 or W <= 0:
        return None
    return round(L, 2), round(W, 2)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
DATA = os.path.join(HERE, 'data')
PROJECT = '74CNN-BRD'
MAP_PATH = os.path.join(HERE, 'device_size_map.json')


def sh(args, timeout=300):
    p = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=timeout, cwd=ROOT)
    return p.returncode, p.stdout, p.stderr


def jload(text):
    i = text.find('{')
    if i < 0:
        return None
    try:
        return json.loads(text[i:])
    except Exception:
        return None


def list_pcbs():
    rc, out, err = sh(['call', 'pcb.documents.list', '--project', PROJECT])
    d = jload(out)
    if not d or not d.get('ok'):
        raise SystemExit(f'pcb.documents.list failed: {err[:200]} {out[:200]}')
    return d['result']['pcbs']


def dump_board(uuid_, name, force=False):
    path = os.path.join(DATA, f'{name}_dump.json')
    if os.path.exists(path) and not force:
        d = json.load(open(path, encoding='utf-8'))
        if d.get('components'):
            return d, None
    rc, out, err = sh(['pcb', 'dump', '--doc', uuid_, '--project', PROJECT,
                       '--no-silk', '--no-rules', '--no-layers'])
    d = jload(out)
    if not d or not d.get('components'):
        return None, f'rc={rc} {err[:200] or out[:200]}'
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    return d, None


def models_3d(uuid_, name, force=False):
    path = os.path.join(DATA, f'{name}_3d.json')
    if os.path.exists(path) and not force:
        d = json.load(open(path, encoding='utf-8'))
        if d.get('result', {}).get('components'):
            return d
    rc, out, err = sh(['pcb', '3d', 'models', '--doc', uuid_, '--project', PROJECT])
    d = jload(out)
    if not d or not d.get('ok'):
        return None
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    return d


def rot_wh(rot, sx, sy):
    r = int(round(rot or 0)) % 360
    if r in (90, 270):
        return sy, sx
    return sx, sy


def main():
    args = sys.argv[1:]
    only = None
    if '--boards' in args:
        only = {x.strip() for x in args[args.index('--boards') + 1].split(',')}
    force = '--force-dump' in args
    sleep_s = 1.0
    if '--sleep' in args:
        sleep_s = float(args[args.index('--sleep') + 1])
    os.makedirs(DATA, exist_ok=True)
    dev_map = {}
    if os.path.exists(MAP_PATH):
        dev_map = json.load(open(MAP_PATH, encoding='utf-8'))

    pcbs = sorted(list_pcbs(), key=lambda p: p['name'])
    report = {'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%S'), 'boards': []}
    for idx, p in enumerate(pcbs):
        name, uuid_ = p['name'], p['uuid']
        if only and name not in only:
            continue
        d, err = dump_board(uuid_, name, force)
        if d is None:
            report['boards'].append({'name': name, 'uuid': uuid_, 'error': err})
            print(f'[ERR ] {name}: {err}', flush=True)
            continue
        comps = d['components']
        chips = [c for c in comps if str(c.get('designator', '')).startswith('U')]
        unknown = [c.get('device') for c in chips
                   if c.get('device') and c.get('device') not in dev_map]
        if unknown:
            m3 = models_3d(uuid_, name, force=True)
            if m3:
                by_des = {c['designator']: c for c in m3['result']['components']}
                for c in chips:
                    dev = c.get('device')
                    if not dev or dev in dev_map:
                        continue
                    m = by_des.get(c['designator'])
                    if not m or not m.get('transform') or not m['transform'].get('size'):
                        continue
                    s = m['transform']['size']
                    sx, sy = float(s['x']), float(s['y'])
                    if sx <= 0 or sy <= 0:
                        continue
                    fpname = m['footprint']['name']
                    body = body_from_footprint(fpname)
                    dev_map[dev] = {
                        'footprint': fpname,
                        'sx': round(sx, 2), 'sy': round(sy, 2),
                        'sz': round(float(s.get('z') or 0), 2),
                        'bodyL': body[0] if body else None,
                        'bodyW': body[1] if body else None,
                    }
                json.dump(dev_map, open(MAP_PATH, 'w', encoding='utf-8'),
                          ensure_ascii=False, indent=1)
        # 组装芯片盒
        boxes = []
        unmeasured = []
        for c in chips:
            des = c['designator']
            dev = c.get('device')
            info = dev_map.get(dev)
            if not info:
                unmeasured.append(des)
                continue
            # 本体 L×W 优先（封装名），否则 3D 模型尺寸
            L = info.get('bodyL') or info['sx']
            Wd = info.get('bodyW') or info['sy']
            w, h = rot_wh(c.get('rotation'), L, Wd)
            x, y = c['x'], c['y']
            boxes.append({
                'des': des, 'device': dev, 'layer': c.get('layer'),
                'x': x, 'y': y, 'rot': c.get('rotation'),
                'w': round(w, 2), 'h': round(h, 2),
                'area': round(w * h, 1),
                'src': 'footprint' if info.get('bodyL') else 'model3d',
                'minX': x - w / 2, 'maxX': x + w / 2,
                'minY': y - h / 2, 'maxY': y + h / 2,
            })
        pairs = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a['layer'] != b['layer']:
                    continue
                ox = min(a['maxX'], b['maxX']) - max(a['minX'], b['minX'])
                oy = min(a['maxY'], b['maxY']) - max(a['minY'], b['minY'])
                if ox > 0.5 and oy > 0.5:
                    pairs.append({
                        'a': a['des'], 'b': b['des'], 'layer': a['layer'],
                        'ox': round(ox, 1), 'oy': round(oy, 1),
                        'area': round(ox * oy, 1),
                        'aDev': a['device'], 'bDev': b['device'],
                    })
        rec = {
            'name': name, 'uuid': uuid_,
            'components': len(comps), 'chips': len(chips),
            'chipsMeasured': len(boxes), 'chipsUnmeasured': unmeasured,
            'chipOverlaps': pairs, 'ok': not pairs,
            'chipBoxes': boxes,
        }
        report['boards'].append(rec)
        flag = 'FAIL' if pairs else 'PASS'
        print(f'[{flag}] {name}: comps={len(comps)} chips={len(chips)} '
              f'meas={len(boxes)} overlaps={len(pairs)}', flush=True)
        for q in sorted(pairs, key=lambda z: -z['area'])[:6]:
            print(f'        {q["a"]}({q["aDev"]}) x {q["b"]}({q["bDev"]}) '
                  f'ov {q["ox"]}x{q["oy"]} area {q["area"]}', flush=True)
        json.dump(report, open(os.path.join(HERE, 'report_v2.json'), 'w',
                               encoding='utf-8'), ensure_ascii=False, indent=1)
        if sleep_s:
            time.sleep(sleep_s)
    bad = [(b['name'], len(b['chipOverlaps'])) for b in report['boards']
           if b.get('chipOverlaps')]
    print('\n== summary ==')
    print(f'boards={len(report["boards"])} chipOverlapBoards={len(bad)}')
    for n, k in bad:
        print(f'  {n}: {k} pairs')
    errs = [b['name'] for b in report['boards'] if b.get('error')]
    if errs:
        print('errors:', ','.join(errs))


if __name__ == '__main__':
    main()
