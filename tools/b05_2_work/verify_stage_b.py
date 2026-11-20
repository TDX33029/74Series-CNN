import json, math, sys
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b05_2_work')
from geom import BY

plan = json.load(open('passive_plan.json', encoding='utf-8'))['plan']

def pads_at(des, x, y, rot):
    c = BY[des]; out = []
    cx, cy = c['x'], c['y']
    for p in c['pins']:
        ox, oy = p['x'] - cx, p['y'] - cy
        if rot == 90: ox, oy = -oy, ox
        elif rot == 180: ox, oy = -ox, -oy
        out.append((x+ox, y+oy, max(p['pad'][1], p['pad'][2])/2.0, des, p['n']))
    return out

front_th = []   # chips at final positions + header
for c in BY.values():
    if not c['d'].startswith('U'): continue
    # use chip_plan positions
chips = json.load(open('chip_plan.json', encoding='utf-8'))['plan']
for des, x, y, rot in chips:
    front_th += pads_at(des, x, y, rot)
for p in BY['J20402']['pins']:
    front_th.append((p['x'], p['y'], max(p['pad'][1], p['pad'][2])/2.0, 'J20402', p['n']))

back = []
for p in plan:
    if p['layer'] != 2: continue
    back += pads_at(p['des'], p['x'], p['y'], p['rot'])

print('front TH pads', len(front_th), 'back SMD pads', len(back))

def mindist(a, b):
    return math.hypot(a[0]-b[0], a[1]-b[1])

# min centre distance back SMD vs front TH
worst = []
for b in back:
    m = min(front_th, key=lambda f: mindist(b, f))
    worst.append((mindist(b, m), b[3]+'_'+b[4], m[3]+'_'+m[4]))
worst.sort()
print('\nmin back-SMD -> front-TH centre distances:')
for w in worst[:8]: print('   %.2f  %s -> %s' % w)
print('   ... max %.2f' % worst[-1][0])

# back vs back clearance (rect approximated by circle radius)
bb = []
for i in range(len(back)):
    for j in range(i+1, len(back)):
        a, b = back[i], back[j]
        if a[3] == b[3]: continue
        bb.append((mindist(a, b)-a[2]-b[2], a[3]+'_'+a[4], b[3]+'_'+b[4]))
bb.sort()
print('\nmin back-back edge gaps:')
for w in bb[:6]: print('   %.2f  %s / %s' % w)

# LED (front) vs back SMD
leds = [p for p in plan if p['des'].startswith('LED')]
ledp = []
for p in leds: ledp += pads_at(p['des'], p['x'], p['y'], 0)
w2 = []
for b in back:
    m = min(ledp, key=lambda f: mindist(b, f))
    w2.append((mindist(b, m), b[3]+'_'+b[4], m[3]+'_'+m[4]))
w2.sort()
print('\nmin back-SMD -> LED pad centre distances:')
for w in w2[:5]: print('   %.2f  %s -> %s' % w)

# board bounds for everything
allp = front_th + back + ledp
print('\nextent x[%.1f,%.1f] y[%.1f,%.1f]' % (min(p[0]-p[2] for p in allp), max(p[0]+p[2] for p in allp),
                                               min(p[1]-p[2] for p in allp), max(p[1]+p[2] for p in allp)))
print('margins L%.1f R%.1f T%.1f B%.1f' % (min(p[0]-p[2] for p in allp), 3937.0079-max(p[0]+p[2] for p in allp),
                                            -max(p[1]+p[2] for p in allp), 3228.3465+min(p[1]-p[2] for p in allp)))
