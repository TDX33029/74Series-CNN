#!/usr/bin/env python3
"""端板“单面两排 30p”统一重排：
1) 把 IC 整体移出连接器带（下排上移 / 上排下移）。
2) 带内 Q/R 按“行”重排：Q 左右交替，R 尽量全放右侧走廊，y 严格不变。
"""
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


def hit(a, b, g=6.0):
    return not (a[2] + g <= b[0] or b[2] + g <= a[0] or
                a[3] + g <= b[1] or b[3] + g <= a[1])


def rows_for(drv):
    d = {}
    for p in drv:
        d.setdefault(round(p['y'], 3), []).append(p)
    return [d[y] for y in sorted(d)]


def options(row):
    q = [p for p in row if p['kind'] == 'Q']
    rs = sorted([p for p in row if p['kind'] == 'R'], key=lambda p: p['ref'])
    if not q:
        a = [(p, x) for p, x in zip(rs, [3579.0, 3626.7, 3747.0, 3535.0])]
        b = [(p, x) for p, x in zip(rs, [3626.7, 3747.0, 3579.0])]
        return [a, b]
    if len(q) > 1:
        return []
    right = [(q[0], 3535.0)] + [(p, x) for p, x in zip(rs, [3626.7, 3747.0, 3579.0])]
    left = [(q[0], 338.0)] + [(p, x) for p, x in zip(rs, [3579.0, 3626.7, 3747.0])]
    return [right, left]


def solve_row(row, fixed, ext, rects):
    for opt in options(row):
        clash = False
        for p, x in opt:
            q = dict(p, x=x)
            r = bb(q)
            if r[0] < 40 or r[2] > 3897:
                clash = True
                break
            for o in fixed:
                if hit(r, bb(o), 0.0):
                    clash = True
                    break
            for er in rects:
                if hit(r, er, 0.0):
                    clash = True
                    break
            for e in ext:
                if hit(r, bb(e), 0.0):
                    clash = True
                    break
            if clash:
                break
        if not clash:
            return opt
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--group', required=True)
    ap.add_argument('--board', type=int, required=True)
    ap.add_argument('--skip-b05b1', action='store_true')
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, 'split_projects.json'))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not g:
        raise SystemExit('unknown group')
    f = os.path.join(AUTH, '%s_pcb_b%d.json' % (g, a.board))
    lay = load(f)
    conns = lay.get('conns') or {}
    if len(conns) != 2:
        return
    parts = [p for p in lay['parts'] if p.get('kind') != 'EXT']
    ext = [p for p in lay['parts'] if p.get('kind') == 'EXT']
    rects = [(x - CONN_W / 2, y - CONN_H / 2, x + CONN_W / 2, y + CONN_H / 2)
             for x, y, _ in conns.values()]
    lo = min(r[1] for r in rects)
    hi = max(r[3] for r in rects)
    bottom = any(y < 1000 for _, y, _ in conns.values())
    ics = [p for p in parts if p.get('kind') == 'IC']
    for p in ics:
        r = bb(p)
        if r[1] < hi and r[3] > lo:
            if bottom:
                p['y'] += hi + 6.0 - r[1]
            else:
                p['y'] -= r[3] - lo + 6.0
    drv = [p for p in parts if p.get('kind') in ('Q', 'R')
           and bb(p)[1] < hi and bb(p)[3] > lo
           and any(bb(p)[0] < rr[2] and bb(p)[2] > rr[0] for rr in rects)]
    rowys = {round(p['y'], 3) for p in drv}
    allrows = [p for p in parts
               if p.get('kind') in ('Q', 'R') and round(p['y'], 3) in rowys]
    fixed = [p for p in parts if p not in allrows and p.get('kind') != 'LED']
    assigned = []
    for y in sorted(rowys):
        row = [p for p in allrows if round(p['y'], 3) == y]
        opt = solve_row(row, fixed + [q for q, _ in assigned], ext, rects)
        if opt is None:
            print('  !! 行无解', [(p['ref'], p['kind'], p['y']) for p in row])
            continue
        for p, x in opt:
            p['x'] = x
            assigned.append((p, x))
    dump(f, lay)
    print('  IC', len(ics), '驱动行', len(rowys), '已排', len(assigned))


if __name__ == '__main__':
    main()
