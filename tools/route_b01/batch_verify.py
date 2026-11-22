#!/usr/bin/env python3
"""主控批量复核:独立解析各板代理留档的原始 final_drc.json + final dump。
不采信代理报告文字,只看原始DRC。
用法: python tools/route_b01/batch_verify.py <板名> [--dir <route_b03>]
"""
import sys, json, os, glob
from collections import Counter
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

board = sys.argv[1] if len(sys.argv) > 1 else 'B03-2_MEMORY'
subdir = 'route_b03'
if '--dir' in sys.argv:
    subdir = sys.argv[sys.argv.index('--dir') + 1]
base = 'tools/route_b01/%s' % subdir

PWR = {'GND', '+5V', '+VLED'}
def ispwr(n):
    return any(x == n or n.endswith('/' + x) for x in PWR)

def parse_drc(p):
    t = open(p, encoding='utf-8', errors='replace').read()
    d = json.JSONDecoder().raw_decode(t.lstrip())[0]
    counts = d.get('counts', {})
    clr = counts.get('Clearance Error',
                     sum(1 for v in d['violations'] if 'Clearance' in v.get('rule', '')))
    # 有些 violation(如 Netlist Error)无 net 字段,单列出来
    other = [v for v in d['violations'] if 'net' not in v]
    sig = [v for v in d['violations'] if 'net' in v and not ispwr(v['net'])]
    pwr = [v for v in d['violations'] if 'net' in v and ispwr(v['net'])]
    return clr, sig, pwr, counts, other

# 找该板的 final_drc 原始文件
drc_files = sorted(glob.glob(os.path.join(base, '%s*final_drc*.json' % board)))
if not drc_files:
    drc_files = sorted(glob.glob(os.path.join(base, '%s*drc*.json' % board)))
print('===== 主控批量复核:', board, '=====')
print('找到原始DRC文件:', [os.path.basename(f) for f in drc_files[-5:]])

for p in drc_files:
    if 'batch' in os.path.basename(p) or 'baseline' in os.path.basename(p) or 'retry' in os.path.basename(p):
        continue
    try:
        clr, sig, pwr, counts, other = parse_drc(p)
        print('\n[%s]' % os.path.basename(p))
        print('  Clearance=%d  信号网未连接点=%d  电源网=%d  其它=%d  counts=%s' % (
            clr, len(sig), len(pwr), len(other), counts))
        if sig:
            print('  信号网分布:', dict(Counter(v['net'].split('/')[-1] for v in sig)))
        if other:
            print('  其它类违规rule:', dict(Counter(v.get('rule', '?') for v in other)))
        verdict = 'PASS' if clr == 0 else 'FAIL(Clearance>0)'
        print('  主控判定:', verdict)
    except Exception as e:
        print('  解析失败:', e)

# 若有 final dump,核查板内/角度/铺铜
dumps = sorted(glob.glob(os.path.join(base, '%s_final.json' % board)) +
               glob.glob(os.path.join(base, '%s_MASTER_ACCEPT.json' % board)))
dumps = [f for f in dumps if not f.endswith('.capture.json')]
for p in dumps[-1:]:
    try:
        d = json.load(open(p, encoding='utf-8'))
        comps = d.get('components', [])
        ys = [float(c['y']) for c in comps]
        ol = d['outline']
        # outline 可能是 dict{bbox:{...}} 或 list[{polygon:[...]}]
        if isinstance(ol, dict):
            bb = ol['bbox']
            ymin, ymax = bb['minY'], bb['maxY']
        else:
            nums = []
            for o in ol:
                poly = o.get('polygon', []) if isinstance(o, dict) else o
                nums.extend(v for v in poly if isinstance(v, (int, float)))
            ymin, ymax = min(nums[1::2]), max(nums[1::2])
        inb = sum(1 for y in ys if ymin <= y <= ymax)
        cu = d['copper']
        lines = cu['lines']
        kinds = Counter()
        for l in lines:
            dx = abs(float(l['endX']) - float(l['startX']))
            dy = abs(float(l['endY']) - float(l['startY']))
            if dy < 0.05 or dx < 0.05 or abs(dx - dy) < 0.05:
                kinds['std'] += 1
            else:
                kinds['other'] += 1
        print('\n[%s]' % os.path.basename(p))
        print('  元件=%d 板内=%d 层数=%d 走线=%d 过孔=%d 铺铜=%d' % (
            len(comps), inb, d.get('copperLayers'), len(lines),
            len(cu.get('vias', [])), len(cu.get('pours', []))))
        print('  走线角度: 标准=%d 非标准=%d' % (kinds['std'], kinds['other']))
    except Exception as e:
        print('  dump解析失败:', e)
