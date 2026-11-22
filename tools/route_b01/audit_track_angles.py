#!/usr/bin/env python3
"""量化审计B01走线角度合规性(铁律14)。
标准角度:水平(dy≈0) / 竖直(dx≈0) / 45度(|dx|≈|dy|)。
用法: python audit_track_angles.py <dump.json> [--only-nets NET1,NET2,...]
"""
import sys, json, math
from collections import Counter, defaultdict
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

path = sys.argv[1] if len(sys.argv) > 1 else 'tools/route_b01/B01_signal_rework_done.json'
only = None
if '--only-nets' in sys.argv:
    only = set(sys.argv[sys.argv.index('--only-nets') + 1].split(','))

d = json.load(open(path, encoding='utf-8'))
lines = d['copper']['lines']
EPS = 0.05  # mil 量化容差

def kind(dx, dy):
    ax, ay = abs(dx), abs(dy)
    if ay < EPS and ax > EPS:
        return 'H'
    if ax < EPS and ay > EPS:
        return 'V'
    if abs(ax - ay) < EPS and ax > EPS:
        return 'D45'
    return 'BAD'

total = 0
bad = []
by_net = defaultdict(lambda: Counter())
for l in lines:
    net = l.get('net', '')
    if only and net not in only:
        continue
    dx = float(l['endX']) - float(l['startX'])
    dy = float(l['endY']) - float(l['startY'])
    k = kind(dx, dy)
    by_net[net][k] += 1
    total += 1
    if k == 'BAD':
        bad.append((net, l.get('primitiveId'), round(dx, 2), round(dy, 2),
                    round(math.degrees(math.atan2(dy, dx)), 1)))

cnt = Counter()
for c in by_net.values():
    cnt.update(c)
print('=== 走线角度审计:', path, '===')
print('总线段=', total, ' 标准(H/V/D45)=', cnt['H'] + cnt['V'] + cnt['D45'],
      ' 非标准(BAD)=', len(bad))
print('分类:', dict(cnt))
if bad:
    print('\n--- 非标准角度网段(前40) ---')
    for b in bad[:40]:
        print('  net=%-32s id=%s dx=%s dy=%s angle=%s°' % b)
    print('  ... 共', len(bad), '段')
else:
    print('\n✅ 全部为标准角度(水平/竖直/45°)')
