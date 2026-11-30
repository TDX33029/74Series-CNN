#!/usr/bin/env python3
"""端板单面两排 30p：从备份恢复原始布局，再把连接器带内 Q/R 用 CSP 重排。"""
import argparse, itertools, json, os, sys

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


def hit(a, b, g=0.0):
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
    fn = '%s_pcb_b%d.json' % (g, a.board)
    f = os.path.join(AUTH, fn)
    bakf = os.path.join(BAK, fn)
    if not os.path.exists(bakf):
        raise SystemExit('no backup ' + bakf)
    lay = load(f)
    bak = load(bakf)
    old = {p['ref']: p for p in bak['parts']}
    for p in lay['parts']:
        o = old.get(p['ref'])
        if not o:
            continue
        if p.get('kind') in ('IC', 'Q', 'R'):
            p['x'], p['y'] = o['x'], o['y']
    conns = lay.get('conns') or {}
    if len(conns) != 2:
        raise SystemExit('need 2 conns')
    ext = [p for p in lay['parts'] if p.get('kind') == 'EXT']
    parts = [p for p in lay['parts'] if p.get('kind') != 'EXT']
    rects = [(x - CONN_W / 2, y - CONN_H / 2, x + CONN_W / 2, y + CONN_H / 2)
             for x, y, _ in conns.values()]
    lo = min(r[1] for r in rects)
    hi = max(r[3] for r in rects)
    bottom = any(y < 1000 for _, y, _ in conns.values())

    # 1) 整体平移 IC，保持相对布局
    ics = [p for p in parts if p.get('kind') == 'IC']
    if ics:
        ov = [p for p in ics if bb(p)[1] < hi and bb(p)[3] > lo]
        if ov:
            if bottom:
                delta = hi + 6.0 - min(bb(p)[1] for p in ov)
            else:
                delta = -(max(bb(p)[3] for p in ov) - lo + 6.0)
            for p in ics:
                p['y'] += delta
            print('  IC 平移 %.3f mil' % delta)

    # 2) 需要重排的行：先按 y 聚合全部 Q/R，再筛出至少一件本体压连接器带的行
    allby = {}
    for p in parts:
        if p.get('kind') in ('Q', 'R'):
            allby.setdefault(round(p['y'], 3), []).append(p)
    need = set()
    for p in parts:
        if p.get('kind') not in ('Q', 'R'):
            continue
        r = bb(p)
        if r[1] < hi and r[3] > lo and any(r[0] < rr[2] and r[2] > rr[0] for rr in rects):
            need.add(round(p['y'], 3))
    rows = {y: allby[y] for y in need}
    rowys = sorted(rows, key=lambda y: len(rows[y]))
    base = [p for p in parts
            if not (p.get('kind') in ('Q', 'R') and round(p['y'], 3) in rows)]

    def opts(row):
        qs = [p for p in row if p['kind'] == 'Q']
        rs = [p for p in row if p['kind'] == 'R']
        cand = {p['ref']: ([338.0, 3535.0] if p['kind'] == 'Q'
                           else [338.0, 420.0, 3535.0, 3579.0, 3626.7, 3747.0])
                for p in row}
        out = []
        for vals in itertools.product(*[cand[p['ref']] for p in row]):
            pp = {p['ref']: dict(p, x=x) for p, x in zip(row, vals)}
            # 同行不重叠
            for i, p in enumerate(row):
                for q in row[i + 1:]:
                    if hit(bb(pp[p['ref']]), bb(pp[q['ref']]), 0.0):
                        break
                else:
                    continue
                break
            else:
                # 与固定件/连接器/排针
                ok = True
                for p in row:
                    r = bb(pp[p['ref']])
                    if r[0] < 40 or r[2] > 3897:
                        ok = False
                        break
                    for o in base:
                        if hit(r, bb(o), 0.0):
                            ok = False
                            break
                    for er in rects:
                        if hit(r, er, 0.0):
                            ok = False
                            break
                    for e in ext:
                        if hit(r, bb(e), 0.0):
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    continue
                cost = sum(1 for p in row if abs(pp[p['ref']]['x'] - 3752) > 1000)
                dist = sum(abs(pp[p['ref']]['x'] - 3752) for p in row)
                out.append((cost, dist, pp))
        out.sort(key=lambda z: (z[0], z[1]))
        return out

    best = [None, 10 ** 9, 10 ** 9]

    def rec(i, chosen):
        if i == len(rowys):
            cost = sum(1 for y in rowys for p in rows[y]
                       if abs(chosen[y][p['ref']]['x'] - 3752) > 1000)
            dist = sum(abs(chosen[y][p['ref']]['x'] - 3752)
                       for y in rowys for p in rows[y])
            if cost < best[1] or (cost == best[1] and dist < best[2]):
                best[0], best[1], best[2] = dict(chosen), cost, dist
            return
        y = rowys[i]
        for cost, dist, pp in opts(rows[y]):
            # 与已选行交叉检查
            ok = True
            for yy, other in chosen.items():
                for p in rows[y]:
                    for q in rows[yy]:
                        if hit(bb(pp[p['ref']]), bb(other[q['ref']]), 0.0):
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    break
            if ok:
                chosen[y] = pp
                rec(i + 1, chosen)
                del chosen[y]

    rec(0, {})
    if best[0] is None:
        print('  !! CSP 无解', [(p['ref'], p['kind'], p['y']) for y in rowys for p in rows[y]])
        return
    for y, pp in best[0].items():
        for p in rows[y]:
            p['x'] = pp[p['ref']]['x']
    dump(f, lay)
    print('  CSP 行', len(rowys), '远置', best[1], '距离和 %.1f' % best[2])


if __name__ == '__main__':
    main()
