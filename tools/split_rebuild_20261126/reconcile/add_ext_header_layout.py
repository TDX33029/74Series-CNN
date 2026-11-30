#!/usr/bin/env python3
"""把 build 的 ext_conns 排针加进 PCB 布局 json。

--edge left   内板：竖排 2x32 在左走廊 x=107.5，保留 4 个 30p
--edge top    组顶板：横排 2x32 在顶边，删除 J1/J2
--edge bottom 组底板：横排 2x32 在底边，删除 J3/J4
"""
import argparse, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcb_layout3 as L

ROOT = os.path.dirname(HERE); AUTH = os.path.join(ROOT, '.work', 'auth')
FP = 'HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2'


def load(p):
    with open(p, encoding='utf-8') as f: return json.load(f)


def dump(p, o):
    with open(p, 'w', encoding='utf-8', newline='\n') as f: json.dump(o, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--group', required=True)
    ap.add_argument('--board', type=int, required=True)
    ap.add_argument('--edge', required=True, choices=['left', 'top', 'bottom'])
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, 'split_projects.json'))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    build = load(os.path.join(AUTH, g + '_build.json'))
    bd = build['boards'][a.board - 1]
    exts = bd.get('ext_conns') or []
    if len(exts) != 1:
        raise SystemExit('board has %d ext_conns' % len(exts))
    ext = exts[0]
    p = os.path.join(AUTH, '%s_pcb_b%d.json' % (g, a.board))
    lay = load(p)
    if any(q['ref'] == ext['ref'] for q in lay['parts']):
        print('already present', ext['ref']); return 0
    if a.edge == 'left':
        x, y, rot, w, h = 107.5, 1614.173, 90, 205.002, 3226.54
    elif a.edge == 'top':
        # 端板顶边已无 J1/J2：排针本体贴顶边，bbox y=3023.3..3228.346
        x, y, rot, w, h = L.CONN_CX, 3228.3465 - 102.501, 0, 3226.54, 205.002
        for k in ('J1', 'J2'):
            lay.get('conns', {}).pop(k, None)
    else:
        # 端板底边已无 J3/J4：排针本体贴底边，bbox y=0..205
        x, y, rot, w, h = L.CONN_CX, 102.501, 0, 3226.54, 205.002
        for k in ('J3', 'J4'):
            lay.get('conns', {}).pop(k, None)
    lay['parts'].append({'ref': ext['ref'], 'kind': 'EXT', 'fp': ext['fp'],
                         'layer': 1, 'x': x, 'y': y, 'w': w, 'h': h, 'rot': rot,
                         'edge': a.edge})
    dump(p, lay)
    print('added %s to %s b%d edge=%s at %.1f,%.1f rot=%d conns=%s'
          % (ext['ref'], g, a.board, a.edge, x, y, rot, list(lay.get('conns', {}))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
