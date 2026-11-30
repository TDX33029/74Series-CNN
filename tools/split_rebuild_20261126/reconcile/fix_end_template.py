#!/usr/bin/env python3
"""端板单面两排 30p：按 B05-1 已验证的行模板重排驱动件。
每个 LED 行：Q 右(3535) / Q 左(338) 交替，R 固定 3626.7 / 3747；
R-only 行放 3535。IC 整体平移出连接器带。"""
import argparse, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, '.work', 'auth')
BAK = os.path.join(ROOT, '.work', 'backup_extfix_20261130')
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--group', required=True)
    ap.add_argument('--board', type=int, required=True)
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, 'split_projects.json'))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    fn = '%s_pcb_b%d.json' % (g, a.board)
    f = os.path.join(AUTH, fn)
    bakf = os.path.join(BAK, fn)
    lay = load(f)
    bak = load(bakf)
    old = {p['ref']: p for p in bak['parts']}
    for p in lay['parts']:
        o = old.get(p['ref'])
        if o and p.get('kind') in ('IC', 'Q', 'R'):
            if p.get('kind') == 'IC':
                p['y'] = o['y']   # IC 的 x 已被 ext 重排到左界 215，不能回退
            else:
                p['x'], p['y'] = o['x'], o['y']
    conns = lay.get('conns') or {}
    if len(conns) != 2:
        raise SystemExit('need 2 conns')
    rects = [(x - CONN_W / 2, y - CONN_H / 2, x + CONN_W / 2, y + CONN_H / 2)
             for x, y, _ in conns.values()]
    lo = min(r[1] for r in rects)
    hi = max(r[3] for r in rects)
    bottom = any(y < 1000 for _, y, _ in conns.values())
    parts = [p for p in lay['parts'] if p.get('kind') != 'EXT']
    ics = [p for p in parts if p.get('kind') == 'IC']
    ov = [p for p in ics if bb(p)[1] < hi and bb(p)[3] > lo]
    if ov:
        delta = (hi + 6.0 - min(bb(p)[1] for p in ov)) if bottom else -(max(bb(p)[3] for p in ov) - lo + 6.0)
        for p in ics:
            p['y'] += delta
        print('  IC 平移 %.3f' % delta)
    # 行列表
    rows = {}
    for p in parts:
        if p.get('kind') in ('Q', 'R'):
            rows.setdefault(round(p['y'], 3), []).append(p)
    qrows = sorted(y for y, ps in rows.items() if any(p['kind'] == 'Q' for p in ps))
    for qi, y in enumerate(qrows):
        q = [p for p in rows[y] if p['kind'] == 'Q']
        rs = sorted([p for p in rows[y] if p['kind'] == 'R'], key=lambda p: p['ref'])
        if len(q) == 1:
            q[0]['x'] = 3535.0 if qi % 2 == 0 else 338.0
        for i, p in enumerate(rs):
            p['x'] = [3626.7, 3747.0][i] if i < 2 else 3535.0
    for y, ps in rows.items():
        if any(p['kind'] == 'Q' for p in ps):
            continue
        for p in ps:
            p['x'] = 3535.0
    dump(f, lay)
    print('  Q 行', len(qrows), '总驱动行', len(rows))


if __name__ == '__main__':
    main()
