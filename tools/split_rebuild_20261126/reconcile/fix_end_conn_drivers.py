#!/usr/bin/env python3
"""端板“单面两排 30p”：把与新增同面连接器本体冲突的 Q/R 只改 x、保 y。
不改 IC（IC 另行整体移出连接器带）。"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, '.work', 'auth')
CONN_W, CONN_H = 3005.906, 390.468


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def dump(p, o):
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def bb(p):
    return (p['x'] - p['w'] / 2, p['y'] - p['h'] / 2,
            p['x'] + p['w'] / 2, p['y'] + p['h'] / 2)


def overlap(a, b, g=0.0):
    return not (a[2] + g <= b[0] or b[2] + g <= a[0] or
                a[3] + g <= b[1] or b[3] + g <= a[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--group', required=True)
    ap.add_argument('--board', type=int, required=True)
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, 'split_projects.json'))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not g:
        raise SystemExit('unknown group')
    f = os.path.join(AUTH, '%s_pcb_b%d.json' % (g, a.board))
    lay = load(f)
    conns = lay.get('conns') or {}
    ext = [p for p in lay['parts'] if p.get('kind') == 'EXT']
    rects = [(x - CONN_W / 2, y - CONN_H / 2, x + CONN_W / 2, y + CONN_H / 2)
             for x, y, _ in conns.values()]
    parts = [p for p in lay['parts'] if p.get('kind') != 'EXT']
    bad = []
    for p in parts:
        if p.get('kind') in ('Q', 'R') and any(overlap(bb(p), r) for r in rects):
            bad.append(p)
    print('冲突驱动件', [(p['ref'], p['kind'], p['x'], p['y']) for p in bad])
    for p in sorted(bad, key=lambda q: (q['y'], q['ref'])):
        cand = [338.0, 3535.0] if p['kind'] == 'Q' else [338.0, 3579.0, 3626.7, 3747.0]
        # 右侧优先（靠近 LED）
        cand = sorted(cand, reverse=True)
        ok = None
        for x in cand:
            q = dict(p, x=x)
            r = bb(q)
            if r[0] < 40 or r[2] > 3897:
                continue
            clash = False
            for o in parts:
                if o is p:
                    continue
                if overlap(r, bb(o), 6.0):
                    clash = True
                    break
            for er in rects:
                if overlap(r, er, 6.0):
                    clash = True
                    break
            for e in ext:
                if overlap(r, bb(e), 6.0):
                    clash = True
                    break
            if not clash:
                ok = x
                break
        if ok is None:
            print('  !! 无合法 x', p['ref'], p['kind'], p['y'])
            continue
        p['x'] = ok
        print('  %s %s y=%.1f -> x=%.1f' % (p['ref'], p['kind'], p['y'], ok))
    dump(f, lay)


if __name__ == '__main__':
    main()
