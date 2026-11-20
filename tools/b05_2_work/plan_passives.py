"""B05-2_POOL1 stage B: 32 LEDs front single right column + Q/R modules on layer 2."""
import json, sys, datetime
from collections import defaultdict
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b05_2_work')

COMPS = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b05_2_work\s01_pads.json', encoding='utf-8'))['comps']
BY = {c['d']: c for c in COMPS}
PWR = {'GND', '+5V', '+VLED', 'VCC'}
net = defaultdict(list)
for c in COMPS:
    for p in (c['pins'] or []):
        net[p['net']].append((c['d'], p['n']))

def pin(des, n):
    return {p['n']: p for p in BY[des]['pins']}[n]

# ---------- backup (original positions, captured before any modification) ----------
orig = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b05_2_work\s00_probe.json', encoding='utf-8'))['comps']
bk = {'board': 'B05-2_POOL1', 'pcb_uuid': '36b476940e3fda9d', 'units': 'mil',
      'reason': 'stage-B passives backup (R/Q/LED/RP1 original scattered positions)',
      'timestamp': datetime.datetime.now().isoformat(timespec='seconds'),
      'comps': [{'des': c['d'], 'x': c['x'], 'y': c['y'], 'rot': c['r'], 'layer': c['l'], 'fp': c['fp']}
                for c in orig if c['d'].startswith(('R', 'Q', 'LED'))]}
json.dump(bk, open(r'D:\Document\tempPrj\74Series-CNN\B05-2_POOL1_passives_backup_20261120.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('passives backup comps:', len(bk['comps']))

# ---------- module matching by electrical closure on PCB pads ----------
LEDS = sorted(c['d'] for c in COMPS if c['d'].startswith('LED'))
QS = sorted(c['d'] for c in COMPS if c['d'].startswith('Q'))
RS = sorted(c['d'] for c in COMPS if c['d'].startswith('R') and c['d'] != 'RP1')
mods = {}; uq = set(); ur = set()
for L in LEDS:
    n1, n2 = pin(L, '1')['net'], pin(L, '2')['net']
    if L == 'LEDP1':
        mods[L] = dict(led=L, q=None, r_led='RP1', r_base=None, sig=n2); ur.add('RP1'); continue
    q = [x[0] for x in net[n1] if x[0].startswith('Q')]
    rl = [x[0] for x in net[n2] if x[0].startswith('R')]
    assert len(q) == 1 and len(rl) == 1, (L, q, rl)
    q, rl = q[0], rl[0]
    rb = pin(q, '1')['net']
    rbR = [x[0] for x in net[rb] if x[0].startswith('R')]
    assert len(rbR) == 1, (q, rbR)
    rbR = rbR[0]
    sigs = [p['net'] for p in BY[rbR]['pins'] if p['net'] not in PWR and p['net'] != rb]
    uq.add(q); ur.add(rl); ur.add(rbR)
    mods[L] = dict(led=L, q=q, r_led=rl, r_base=rbR, sig=sigs[0] if sigs else None)
assert uq == set(QS), ('Q uncovered', set(QS) - uq)
assert ur == set(RS) | {'RP1'}, ('R uncovered', (set(RS) | {'RP1'}) - ur)
print('modules %d, Q %d/%d, R %d (incl RP1)' % (len(mods), len(uq), len(QS), len(ur)))

# ---------- grouping ----------
POWER = ['LEDP1']
CONTROL = ['LED_CLK', 'LED_P1_DONE', 'LED_POOL1_MEM_REQ', 'LED_POOL1_MEM_WE', 'LED_RESET_N']
DATA = [l for l in LEDS if l not in POWER and l not in CONTROL]
assert len(CONTROL) == 5 and len(DATA) == 26, (len(CONTROL), len(DATA))

P = 95.0
XG = 70.0            # extra between groups -> cross-group centre distance = 165
LED_X = 3845.0
Y0 = -3156.7         # bottom-most LED (LEDP1), y increases upward (balanced top/bottom margin)
R10K_X, Q_A_X, Q_B_X, R1K_X, RP1_X = 3492.0, 3572.0, 3624.0, 3704.0, 3572.0

order = []  # (group, des, y) bottom -> top
y = Y0
order.append(('POWER', POWER[0], y))
y += P + XG
for i, l in enumerate(CONTROL):
    order.append(('CONTROL', l, y + i * P))
y += (len(CONTROL) - 1) * P + P + XG
for i, l in enumerate(DATA):
    order.append(('DATA', l, y + i * P))

plan = []
qi = 0
for grp, des, yy in order:
    plan.append(dict(grp=grp, des=des, x=LED_X, y=round(yy, 2), rot=0, layer=1))
    m = mods[des]
    if m['q']:
        qx = Q_A_X if qi % 2 == 0 else Q_B_X
        plan.append(dict(grp=grp, des=m['q'], x=qx, y=round(yy, 2), rot=0, layer=2))
        plan.append(dict(grp=grp, des=m['r_led'], x=R1K_X, y=round(yy, 2), rot=90, layer=2))
        plan.append(dict(grp=grp, des=m['r_base'], x=R10K_X, y=round(yy, 2), rot=90, layer=2))
        qi += 1
    else:
        plan.append(dict(grp=grp, des='RP1', x=RP1_X, y=round(yy, 2), rot=90, layer=2))

ys = [o[2] for o in order]
print('LED rows:', len(order), 'y from %.1f to %.1f' % (ys[0], ys[-1]))
print('extent %.1f, board usable %.1f' % (ys[-1] - ys[0], 3228.3465 - 2 * (11.8 + 27.55)))
print('gaps:', [round(ys[i+1]-ys[i], 1) for i in range(len(ys)-1)][:8], '...')
print('Q stagger: A=%d B=%d' % (qi - qi // 2, qi // 2))
json.dump({'board': 'B05-2_POOL1', 'units': 'mil', 'led_x': LED_X, 'pitch': P, 'cross_group': P + XG,
           'r10k_x': R10K_X, 'q_a_x': Q_A_X, 'q_b_x': Q_B_X, 'r1k_x': R1K_X, 'rp1_x': RP1_X,
           'rows': [dict(grp=g, led=l, y=round(yy, 2)) for g, l, yy in order],
           'modules': mods, 'plan': plan},
          open('passive_plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

def js(batch):
    lines = '\n'.join("  ['%s',%s,%s,%s,%s]," % (p['des'], p['x'], p['y'], p['rot'], p['layer']) for p in batch)
    return """const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
%s
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = []; const moved = [];
for (const [des, x, y, rot, layer] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(layer);
  await a.done();
  moved.push(des); n++;
}
return { placed: n, missing: miss, total: plan.length };
""" % lines

for i in range(0, len(plan), 24):
    open('s11_place_passives_%d.js' % (i // 24), 'w', encoding='utf-8').write(js(plan[i:i + 24]))
print('total placements', len(plan), 'batches', (len(plan) + 23) // 24)
