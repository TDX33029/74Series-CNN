#!/usr/bin/env python3
"""把 V7 不满足（驱动件 y != LED y）的背面驱动件拉回 LED 的精确 y。

只改 x，不改 y；优先靠近原 x，其次右侧走廊、左侧走廊、全板。
约束：板框 / 不压连接器带 / 同层本体+焊盘>=6 / 跨层到正面 TH>=6。
"""
import argparse, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcb_layout3 as L

ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, '.work', 'auth')


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def dump(p, o):
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--group', required=True)
    ap.add_argument('--board', type=int, required=True)
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, 'split_projects.json'))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not g:
        raise SystemExit('unknown group')
    build = load(os.path.join(AUTH, g + '_build.json'))
    roles = load(os.path.join(AUTH, g + '_ledroles.json')).get(str(a.board), {})
    lay = load(os.path.join(AUTH, '%s_pcb_b%d.json' % (g, a.board)))
    tpl = load(os.path.join(AUTH, 'pad_templates.json'))
    parts = lay['parts']
    byref = {p['ref']: p for p in parts}

    def pads(fp, cx, cy, rot, th=True):
        out = []
        for num, q in tpl[fp]['pads'].items():
            if q['layer'] == 12 and not th:
                continue
            dx, dy = L.rot_pt(q['cx'], q['cy'], rot)
            out.append({'x': cx + dx, 'y': cy + dy, 'w': q['w'], 'h': q['h']})
        return out

    front_th = []
    for p in parts:
        if p['layer'] != 1 or p['fp'] not in tpl:
            continue
        for num, q in tpl[p['fp']]['pads'].items():
            if q['layer'] != 12:
                continue
            dx, dy = L.rot_pt(q['cx'], q['cy'], p.get('rot', 0))
            front_th.append({'x': p['x'] + dx, 'y': p['y'] + dy,
                             'w': q['w'], 'h': q['h']})

    def valid(p, x, y):
        w, h, rot, fp = p['w'], p['h'], p.get('rot', 0), p['fp']
        if x - w / 2.0 < L.EDGE or x + w / 2.0 > L.BOARD_W - L.EDGE:
            return False
        if y - h / 2.0 < L.EDGE or y + h / 2.0 > L.BOARD_H - L.EDGE:
            return False
        for cx0, cx1, cy0, cy1 in L.CONN_BANDS:
            if x - w / 2.0 < cx1 and x + w / 2.0 > cx0 and \
               y - h / 2.0 < cy1 and y + h / 2.0 > cy0:
                return False
        my = pads(fp, x, y, rot, True)
        for q in parts:
            if q['ref'] == p['ref'] or q['layer'] != p['layer']:
                continue
            if abs(x - q['x']) * 2 < w + q['w'] - 1e-9 and \
               abs(y - q['y']) * 2 < h + q['h'] - 1e-9:
                return False
            for qp in pads(q['fp'], q['x'], q['y'], q.get('rot', 0), True):
                if any(L.pad_gap(v, qp) < 6.0 - 1e-9 for v in my):
                    return False
        for v in pads(fp, x, y, rot, False):
            for t in front_th:
                if L.pad_gap(v, t) < 6.0 - 1e-9:
                    return False
        return True

    bad = []
    for anchor, r in roles.items():
        led = byref.get(anchor)
        if not led:
            continue
        for key in ('q', 'rled', 'rbase'):
            ref = r.get(key)
            if not ref or ref not in byref:
                continue
            p = byref[ref]
            if p['layer'] != 2:
                bad.append((ref, 'layer', p['layer']))
                continue
            if abs(p['y'] - led['y']) <= 1e-6 and valid(p, p['x'], p['y']):
                continue
            old = (p['x'], p['y'])
            # 候选：原 x，右侧走廊，左侧走廊，再全板 1 mil 扫描
            cand = [p['x']]
            cand += [x for x in (3535.0, 3600.0, 3626.7) if x not in cand]
            cand += [x for x in (104.0, 235.0, 367.0) if x not in cand]
            cand += [x for x in range(40, 3898, 1)]
            hit = None
            for x in cand:
                if valid(p, x, led['y']):
                    hit = x
                    break
            if hit is None:
                bad.append((ref, 'NO_X', old))
                continue
            p['x'] = hit
            p['y'] = led['y']
            print('%s %s: (%.1f,%.1f) -> (%.1f,%.1f)'
                  % (g, ref, old[0], old[1], hit, led['y']))

    dump(os.path.join(AUTH, '%s_pcb_b%d.json' % (g, a.board)), lay)
    print('FAILED', bad)
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
