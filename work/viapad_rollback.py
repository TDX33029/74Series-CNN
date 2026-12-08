#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""回滚 power_via_pad 打进去的过孔（按「不在原始 dump 里」判定），再重铺 + DRC。

用法：python work/viapad_rollback.py B05A_POOL1_b1 [B05A_POOL1_b4 ...]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                        # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OUT = os.path.join(ROOT, '.work_route_20261205/viapad')


def call(args, timeout=1800):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def window():
    rc, so = call(['health'], 60)
    d = jl(so) or {}
    ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else None


def main():
    boards = [x for x in sys.argv[1:] if not x.startswith('--')]
    win = window()
    if not win:
        print('!! 无窗口')
        return 2
    for b in boards:
        g = b.rsplit('_b', 1)[0]
        proj = G.proj_of(g)
        pcb = G.docs(g)[int(b.rsplit('_b', 1)[1])]['pcb']
        base = ['--doc', pcb, '--project', proj, '--window', win]
        rc, so = call(['project', 'open', '--project-uuid', proj, '--window', win,
                       '--allow-discard-unsaved', '--skip-version-check'], 900)
        if not (jl(so) or {}).get('result'):
            print('%s project open 失败，跳过' % b)
            continue
        time.sleep(4)
        d = os.path.join(OUT, b)
        dump = json.load(open(os.path.join(d, 'dump.json'), encoding='utf-8'))
        orig = set()
        for v in (dump.get('copper') or {}).get('vias') or []:
            orig.add((round(float(v['x']), 1), round(float(v['y']), 1)))
        rc, so = call(['pcb', 'via-list', '--fast'] + base, 900)
        vl = jl(so)
        rows = vl if isinstance(vl, list) else (vl or {}).get('vias') or (
            (vl or {}).get('result') or {}).get('vias') or []
        extra = []
        for v in rows:
            try:
                x, y = round(float(v['x']), 1), round(float(v['y']), 1)
            except Exception:
                continue
            if (x, y) not in orig:
                extra.append(v.get('primitiveId') or v.get('id'))
        extra = [e for e in extra if e]
        print('%s 原始孔 %d / 现存 %d / 多出 %d' % (b, len(orig), len(rows), len(extra)))
        if extra:
            for i in range(0, len(extra), 20):
                rc, so = call(['pcb', 'via-delete', '--ids', ','.join(extra[i:i + 20])] + base, 900)
                print('   delete %d rc=%s' % (len(extra[i:i + 20]), rc))
        call(['pcb', 'pour-rebuild'] + base, 2400)
        call(['pcb', 'save'] + base, 900)
        call(['doc', 'reload'] + base, 900)
        rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base, 1200)
        drc = jl(so) or {}
        c = drc.get('counts') or (drc.get('result') or {}).get('counts') or {}
        print('%s DRC %s' % (b, c))
        json.dump(drc, open(os.path.join(d, 'drc_rollback.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
        time.sleep(2)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
