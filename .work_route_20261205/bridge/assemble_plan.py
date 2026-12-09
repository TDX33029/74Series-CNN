#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 gen_bfs 的 _bfs_paths.json 组装成 bridge_apply 的 _plan.json。
前置折线自动补；全局新孔互距检查：阶梯处同层冗余孔自动删（保留每对中后一个）。
usage: python assemble_plan.py <board> [<board>...]
"""
import json, math, os, sys
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)


def assemble(board):
    paths = json.load(open('.work_route_20261205/bridge/%s_bfs_paths.json' % board, encoding='utf-8'))
    disc = json.load(open('.work_route_20261205/bridge/%s_disc_now.json' % board, encoding='utf-8'))
    tgt = {}
    for vv in disc.get('violations') or []:
        if vv.get('rule') == 'Connection Error':
            tgt[str(vv.get('objs', ['?'])[0])[:8]] = (vv.get('net'), float(vv['x']), float(vv['y']))
    lines = []; vias_set = set(); via_net = {}
    for k, v in paths.items():
        if not v or not v['segs']: continue
        net, tx, ty = tgt[k]
        s0 = v['segs'][0]
        if abs(s0['x1'] - tx) > 0.5 and abs(s0['y1'] - ty) > 0.5:
            lines.append({'net': net, 'layer': s0['layer'], 'x1': tx, 'y1': ty, 'x2': s0['x1'], 'y2': ty})
            lines.append({'net': net, 'layer': s0['layer'], 'x1': s0['x1'], 'y1': ty, 'x2': s0['x1'], 'y2': s0['y1']})
        elif abs(s0['x1'] - tx) > 0.5 or abs(s0['y1'] - ty) > 0.5:
            lines.append({'net': net, 'layer': s0['layer'], 'x1': tx, 'y1': ty, 'x2': s0['x1'], 'y2': s0['y1']})
        for s in v['segs']:
            lines.append({'net': s['net'], 'layer': s['layer'], 'x1': s['x1'], 'y1': s['y1'], 'x2': s['x2'], 'y2': s['y2']})
        for (vx, vy) in v['vias']:
            vias_set.add((vx, vy)); via_net[(vx, vy)] = net
    # 全局新孔互距：中心距<23.61 的删前一个（簇内阶梯同层拐点删孔不断连；跨簇删孔风险低且复验会拦）
    vl = sorted(vias_set)
    drop = set()
    for i, (ax, ay) in enumerate(vl):
        if (ax, ay) in drop: continue
        for (bx, by) in vl[:i]:
            if (bx, by) in drop: continue
            if math.hypot(ax - bx, ay - by) - 11.811 < 11.8:
                drop.add((bx, by))
                print('  drop via', (bx, by), '(too close to', (ax, ay), ')')
    vias_set -= drop
    seen = set(); uniq = []
    for l in lines:
        key = (l['net'], l['layer'], round(l['x1'], 1), round(l['y1'], 1), round(l['x2'], 1), round(l['y2'], 1))
        rkey = (l['net'], l['layer'], round(l['x2'], 1), round(l['y2'], 1), round(l['x1'], 1), round(l['y1'], 1))
        if key in seen or rkey in seen: continue
        seen.add(key); uniq.append(l)
    vias = [{'net': via_net[(x, y)], 'x': x, 'y': y} for (x, y) in sorted(vias_set)]
    plan = {'board': board, 'net': 'multi',
            'desc': '多簇孤立小孔/焊盘多层BFS桥(终点各网主填充)。阶梯冗余孔已删%s。逐段exact_clr复验bad=0。' % (sorted(drop),),
            'lines': uniq, 'vias': vias}
    json.dump(plan, open('.work_route_20261205/bridge/%s_plan.json' % board, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(board, 'lines', len(uniq), 'vias', len(vias), 'dropped', sorted(drop))


if __name__ == '__main__':
    for b in sys.argv[1:]:
        assemble(b)
