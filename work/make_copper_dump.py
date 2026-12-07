# -*- coding: utf-8 -*-
"""导出带铜箔的 dump（`pcb dump --include-copper`）到 dumps/<board>.copper.json。

电源缝合必须基于**当前真实铜箔**做间距检查；`dumps/<board>.json` 是布线前的快照
（copper.lines 为空），拿它做检查会把新线画到已有走线上（实测 B05A_b3 撞出
`(+VLED) e3334 ↔ AUTO_5N2776 distance 0mil`）。
"""
import json
import os
import subprocess
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def main():
    board = sys.argv[1]
    import groups as G
    from edalock import eda_lock
    g, no = board.rsplit('_b', 1)
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(no)]['pcb']
    out = os.path.join(ROOT, '.work_route_20261205/dumps', board + '.copper.json')
    with eda_lock(timeout=3600, tag='dump-copper'):
        G.ensure_project(proj)
        G.switch(proj, pcb)
        r = subprocess.run(['easyeda', 'pcb', 'dump', '--include-copper',
                            '--project', proj, '--doc', pcb],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', env=ENV, timeout=2400)
        if r.returncode != 0 or '{' not in (r.stdout or ''):
            print('dump 失败 rc=%s %s' % (r.returncode, (r.stdout or '')[-200:]))
            return 1
        open(out, 'w', encoding='utf-8').write(r.stdout)
        d = json.JSONDecoder().raw_decode(r.stdout[r.stdout.find('{'):])[0]
        co = d.get('copper') or {}
        print('%s copper: lines=%d vias=%d pours=%d -> %s'
              % (board, len(co.get('lines') or []), len(co.get('vias') or []),
                 len(co.get('pours') or []), out))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
