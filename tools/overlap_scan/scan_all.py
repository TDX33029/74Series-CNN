#!/usr/bin/env python3
"""扫描工程内全部 PCB：读取带 bbox 的器件清单，检测同层器件重叠（重点芯片 U*）。

用法:
    python tools/overlap_scan/scan_all.py [--boards B01,B02] [--force]

输出:
    tools/overlap_scan/data/<board>_components.json   原始读取
    tools/overlap_scan/report.json                    汇总
只读，不写入 EDA。
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
DATA = os.path.join(HERE, 'data')
PROJECT = '74CNN-BRD'

EXE = 'easyeda'


def run(cmd, timeout=240):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=timeout, cwd=ROOT)
    return p.returncode, p.stdout, p.stderr


def list_pcbs():
    rc, out, err = run([EXE, 'call', 'pcb.documents.list', '--project', PROJECT])
    if rc != 0:
        raise SystemExit(f'pcb.documents.list failed rc={rc}: {err[:300]}')
    d = json.loads(out)
    if not d.get('ok'):
        raise SystemExit(f'pcb.documents.list not ok: {str(d)[:300]}')
    return d['result']['pcbs']


def read_board(uuid_):
    rc, out, err = run([EXE, 'pcb', 'list', '--include-bbox', '--doc', uuid_,
                        '--project', PROJECT])
    if rc != 0:
        return None, f'rc={rc} {err[:300]}'
    txt = out.strip()
    if not txt.startswith('{'):
        i = txt.find('{')
        if i < 0:
            return None, f'non-json output: {txt[:200]}'
        txt = txt[i:]
    try:
        d = json.loads(txt)
    except Exception as e:
        return None, f'bad json: {e}'
    if not d.get('ok'):
        return None, f"not ok: {json.dumps(d.get('error'), ensure_ascii=False)[:300]}"
    return d, None


def overlap(a, b, tol=1.0):
    """返回 (ox, oy)；同层 bbox 交叠尺寸。tol 为容差 mil。"""
    ox = min(a['maxX'], b['maxX']) - max(a['minX'], b['minX'])
    oy = min(a['maxY'], b['maxY']) - max(a['minY'], b['minY'])
    return ox - tol, oy - tol


def area(b):
    if not b:
        return 0.0
    return abs(b['maxX'] - b['minX']) * abs(b['maxY'] - b['minY'])


def main():
    args = sys.argv[1:]
    only = None
    if '--boards' in args:
        only = {x.strip() for x in args[args.index('--boards') + 1].split(',')}
    force = '--force' in args
    os.makedirs(DATA, exist_ok=True)
    pcbs = list_pcbs()
    pcbs.sort(key=lambda p: p['name'])
    report = {'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%S'), 'boards': []}
    for p in pcbs:
        name, uuid_ = p['name'], p['uuid']
        if only and name not in only:
            continue
        cache = os.path.join(DATA, f'{name}_components.json')
        comps_doc = None
        if os.path.exists(cache) and not force:
            try:
                comps_doc = json.load(open(cache, encoding='utf-8'))
            except Exception:
                comps_doc = None
        if comps_doc is None:
            for attempt in range(3):
                d, err = read_board(uuid_)
                if d is not None:
                    comps_doc = d
                    json.dump(d, open(cache, 'w', encoding='utf-8'),
                              ensure_ascii=False, indent=1)
                    break
                time.sleep(2)
            if comps_doc is None:
                report['boards'].append({'name': name, 'uuid': uuid_,
                                         'error': err})
                print(f'[ERR ] {name}: {err}', flush=True)
                continue
        comps = comps_doc['result']['components']
        by_layer = {1: [], 2: []}
        for c in comps:
            l = c.get('layer')
            if l in by_layer and c.get('bbox'):
                by_layer[l].append(c)
        pairs = []
        for l, lst in by_layer.items():
            for i in range(len(lst)):
                for j in range(i + 1, len(lst)):
                    a, b = lst[i], lst[j]
                    ox, oy = overlap(a['bbox'], b['bbox'])
                    if ox > 0 and oy > 0:
                        pairs.append({
                            'layer': l,
                            'a': a['designator'], 'b': b['designator'],
                            'ox': round(ox, 1), 'oy': round(oy, 1),
                            'area': round(ox * oy, 1),
                            'aIsChip': a['designator'].startswith('U'),
                            'bIsChip': b['designator'].startswith('U'),
                        })
        chip_pairs = [q for q in pairs if q['aIsChip'] and q['bIsChip']]
        chip_other = [q for q in pairs if (q['aIsChip'] != q['bIsChip'])]
        other_pairs = [q for q in pairs if not q['aIsChip'] and not q['bIsChip']]
        chips = [c for c in comps if c['designator'].startswith('U')]
        rec = {
            'name': name, 'uuid': uuid_,
            'components': len(comps), 'chips': len(chips),
            'chipOverlaps': chip_pairs,
            'chipOtherOverlaps': chip_other,
            'otherOverlaps': len(other_pairs),
            'ok': not chip_pairs,
        }
        report['boards'].append(rec)
        flag = 'FAIL' if chip_pairs else 'PASS'
        print(f'[{flag}] {name}: comps={len(comps)} chips={len(chips)} '
              f'chipOverlap={len(chip_pairs)} chipOther={len(chip_other)} '
              f'other={len(other_pairs)}', flush=True)
        for q in chip_pairs[:5]:
            print(f'        CHIP {q["a"]} x {q["b"]} L{q["layer"]} '
                  f'ov={q["ox"]}x{q["oy"]} area={q["area"]}', flush=True)
    json.dump(report, open(os.path.join(HERE, 'report.json'), 'w',
                           encoding='utf-8'), ensure_ascii=False, indent=1)
    bad = [b['name'] for b in report['boards'] if b.get('chipOverlaps')]
    print('\n== summary ==')
    print(f'boards={len(report["boards"])} chipOverlapBoards={len(bad)}')
    print('overlap boards:', ','.join(bad) if bad else '(none)')


if __name__ == '__main__':
    main()
