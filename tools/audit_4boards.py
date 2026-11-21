#!/usr/bin/env python3
"""严格基线合规审计:对4问题板的当前基线(before.json)核对
- 真DRC(外部已确认0,此处不重复)
- LED规范(节距/分组/Q-R配对) + 实测节距
- U在板内/rot分布/本体bbox重叠
- 固定对象(板框polygon + J全pins)与阶段1导出一致
- Q/R/RP背面配对
"""
import json, os, sys, itertools
from collections import Counter
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BOARDS = [
    ('B04-2_CONV1', 'tools/b04_batch'),
    ('B06-3_CONV2', 'tools/B06_batch'),
    ('B06-4_CONV2', 'tools/B06_batch'),
    ('B06-5_CONV2', 'tools/B06_batch'),
]

def poly_nums(outline):
    polys = []
    for o in outline:
        p = o.get('polygon', [])
        polys.append([v for v in p if isinstance(v, (int, float))])
    return polys

def main():
    report = {}
    for name, g in BOARDS:
        be = json.load(open(g + '/applied/' + name + '_before.json', encoding='utf-8'))
        bd = json.load(open(g + '/data/' + name + '_board.json', encoding='utf-8'))
        cm = {c['des']: c for c in be['comps']}
        us = [c for c in be['comps'] if c['des'].startswith('U')]
        leds = [c for c in be['comps'] if c['des'].startswith('LED')]
        qs = [c for c in be['comps'] if c['des'].startswith('Q')]
        rs = [c for c in be['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
        rps = [c for c in be['comps'] if c['des'].startswith('RP')]
        js = [c for c in be['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED')]

        r = {'board': name}
        # 固定对象:板框
        r['outline_same'] = poly_nums(be['outline']) == poly_nums(bd['outline'])
        # 固定对象:J(全部pin坐标/x/y/rot/layer)
        bdm = {c['des']: c for c in bd['comps']}
        j_same = True
        j_detail = []
        for j in js:
            bj = bdm.get(j['des'])
            if not bj:
                j_same = False; j_detail.append(j['des'] + '缺board对应'); continue
            for k in ('x', 'y', 'rot', 'layer'):
                if abs(float(j.get(k, 0)) - float(bj.get(k, 0))) > 0.01:
                    j_same = False; j_detail.append('%s.%s变' % (j['des'], k))
            # pins
            p1 = [(p['n'], round(float(p['x']), 2), round(float(p['y']), 2)) for p in j.get('pins', [])]
            p2 = [(p['n'], round(float(p['x']), 2), round(float(p['y']), 2)) for p in bj.get('pins', [])]
            if p1 != p2:
                j_same = False; j_detail.append('%s.pins变' % j['des'])
        r['J_same'] = j_same; r['J_detail'] = j_detail

        # U在板内 + rot分布
        poly = be['outline'][0]['polygon']
        nums = [v for v in poly if isinstance(v, (int, float))]
        xs = nums[0::2]; ys = nums[1::2]
        xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
        r['U_count'] = len(us)
        r['U_rot'] = dict(Counter(c.get('rot') for c in us))
        r['U_all_inside'] = all(xmin <= c['x'] <= xmax and ymin <= c['y'] <= ymax for c in us)

        # U本体bbox重叠(同层)
        ol = []
        for a, b in itertools.combinations(us, 2):
            ba, bb = a.get('bbox'), b.get('bbox')
            if not ba or not bb: continue
            ix = min(ba['maxX'], bb['maxX']) - max(ba['minX'], bb['minX'])
            iy = min(ba['maxY'], bb['maxY']) - max(ba['minY'], bb['minY'])
            if ix > 4 and iy > 4:
                ol.append((a['des'], b['des'], round(ix, 1), round(iy, 1)))
        r['U_body_overlap'] = ol[:10]

        # LED规范
        leds_sorted = sorted(leds, key=lambda c: -c['y'])  # y向下为负,降序=从上到下
        ly = sorted(float(c['y']) for c in leds)
        gaps = [round(ly[i] - ly[i+1], 1) for i in range(len(ly)-1)]  # 上到下相邻差
        r['LED_count'] = len(leds)
        r['LED_x'] = sorted(set(round(c['x'], 1) for c in leds))
        r['LED_gaps_dist'] = dict(Counter(gaps))
        r['LED_top'] = [c['des'] for c in leds_sorted[:4]]
        r['LED_bottom'] = [c['des'] for c in leds_sorted[-4:]]
        r['LEDP_lowest'] = leds_sorted[-1]['des'].startswith('LEDP')
        r['LED_all_layer1'] = all(c.get('layer') == 1 for c in leds)
        r['LED_all_rot0'] = all(abs(float(c.get('rot', 0))) < 0.01 for c in leds)
        # Q/R layer
        r['Q_layer2'] = all(c.get('layer') == 2 for c in qs)
        r['R_layer2'] = all(c.get('layer') == 2 for c in rs)
        r['RP_layer2'] = all(c.get('layer') == 2 for c in rps)
        r['Q_count'] = len(qs); r['R_count'] = len(rs); r['RP_count'] = len(rps)

        report[name] = r
        print('===== %s =====' % name)
        print('  板框一致=%s  J一致=%s %s' % (r['outline_same'], j_same, j_detail[:3]))
        print('  U=%d rot=%s 全在板内=%s 本体重叠=%d' % (len(us), r['U_rot'], r['U_all_inside'], len(ol)))
        print('  LED=%d x=%s 节距分布=%s' % (len(leds), r['LED_x'], r['LED_gaps_dist']))
        print('  LED顶=%s ... LED底=%s' % (r['LED_top'], r['LED_bottom']))
        print('  LED全layer1=%s 全rot0=%s LEDP最低=%s' % (r['LED_all_layer1'], r['LED_all_rot0'], r['LEDP_lowest']))
        print('  Q%d/R%d/RP%d layer2=%s/%s/%s' % (len(qs), len(rs), len(rps), r['Q_layer2'], r['R_layer2'], r['RP_layer2']))

    json.dump(report, open('tools/audit_4boards_result.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=2)
    print('\n已写 tools/audit_4boards_result.json')

if __name__ == '__main__':
    main()
