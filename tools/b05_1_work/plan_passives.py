"""B05-1_POOL1 stage B: LEDs (front, single right column) + Q/R modules (layer 2)."""
import json
from collections import defaultdict

COMPS = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b05_1_work\all_comps_pads.json', encoding='utf-8'))
BY = {c['d']: c for c in COMPS}
PWR = {'GND', '+5V', '+VLED'}
net = defaultdict(list)
for c in COMPS:
    for p in (c['pins'] or []):
        net[p['net']].append((c['d'], p['n']))

# ---------- module matching (electrical closure on PCB pads) ----------
LEDS = sorted(c['d'] for c in COMPS if c['d'].startswith('LED'))
QS = sorted(c['d'] for c in COMPS if c['d'].startswith('Q'))
RS = sorted(c['d'] for c in COMPS if c['d'].startswith('R') and c['d'] != 'RP1')

modules = {}
used_q, used_r = set(), set()
for L in LEDS:
    pins = {p['n']: p['net'] for p in BY[L]['pins']}
    if L == 'LEDP1':
        modules[L] = dict(led=L, q=None, r_led='RP1', r_base=None, sig=pins['2'])
        continue
    q = [m[0] for m in net[pins['1']] if m[0].startswith('Q')]
    r_led = [m[0] for m in net[pins['2']] if m[0].startswith('R')]
    assert len(q) == 1 and len(r_led) == 1, (L, q, r_led)
    q = q[0]
    r_led = r_led[0]
    rb = [p['net'] for p in BY[q]['pins'] if p['n'] == '1'][0]
    r_base = [m[0] for m in net[rb] if m[0].startswith('R')]
    assert len(r_base) == 1, (q, r_base)
    r_base = r_base[0]
    sig = [p['net'] for p in BY[r_base]['pins'] if p['net'] not in PWR and p['net'] != rb][0]
    used_q.add(q); used_r.add(r_led); used_r.add(r_base)
    modules[L] = dict(led=L, q=q, r_led=r_led, r_base=r_base, sig=sig)

assert used_q == set(QS), (set(QS) - used_q)
assert used_r == set(RS), (set(RS) - used_r)
print('modules:', len(modules), ' Q used', len(used_q), ' R used', len(used_r))

# ---------- grouping ----------
POWER = ['LEDP1']
CONTROL = ['LED_C1', 'LED_MEM_ACK', 'LED_MEM_DONE', 'LED_P1_START', 'LED_POOL1_BUSY',
           'LED_POOL1_BUSY_N', 'LED_POOL1_MEM_NCE_IN', 'LED_POOL1_MEM_NCE_OUT']
DATA = [l for l in LEDS if l not in POWER and l not in CONTROL]
assert len(POWER) == 1 and len(CONTROL) == 8 and len(DATA) == 23, (len(CONTROL), len(DATA))

P = 95.0
XG = 70.0          # extra between groups -> cross-group centre distance = P + XG = 165
LED_X = 3845.0
Y0 = -3150.0       # bottom-most LED (LEDP1)
R10K_X, Q_A_X, Q_B_X, R1K_X = 3492.0, 3572.0, 3624.0, 3704.0
R_LEG, Q_LEG = 76.0, 52.0

order = []
y = Y0
order.append(('POWER', POWER[0], y))
y += P + XG
for i, l in enumerate(CONTROL):
    order.append(('CONTROL', l, y + i * P))
y += (len(CONTROL) - 1) * P + P + XG
for i, l in enumerate(DATA):
    order.append(('DATA', l, y + i * P))

plan = []
for idx, (grp, des, yy) in enumerate(order):
    plan.append(dict(grp=grp, des=des, x=LED_X, y=round(yy, 2), rot=0, layer=1))
    m = modules[des]
    qx = Q_A_X if idx % 2 == 0 else Q_B_X
    if m['q']:
        plan.append(dict(grp=grp, des=m['q'], x=qx, y=round(yy, 2), rot=0, layer=2))
        plan.append(dict(grp=grp, des=m['r_led'], x=R1K_X, y=round(yy, 2), rot=90, layer=2))
    else:
        # LEDP1: current limiting resistor is RP1, no transistor
        plan.append(dict(grp=grp, des='RP1', x=qx, y=round(yy, 2), rot=90, layer=2))
    if m['r_base']:
        plan.append(dict(grp=grp, des=m['r_base'], x=R10K_X, y=round(yy, 2), rot=90, layer=2))

print('LED rows:', len(order), 'first', order[0], 'last', order[-1])
print('total placements:', len(plan))
ys = [o[2] for o in order]
print('gaps between consecutive LED centres:', [round(ys[i+1]-ys[i], 1) for i in range(len(ys)-1)][:12], '...')
json.dump({'board': 'B05-1_POOL1', 'led_x': LED_X, 'pitch': P, 'cross_group': P + XG,
           'r10k_x': R10K_X, 'q_a_x': Q_A_X, 'q_b_x': Q_B_X, 'r1k_x': R1K_X,
           'rows': [dict(grp=g, led=l, y=round(yy, 2)) for g, l, yy in order],
           'modules': modules, 'plan': plan},
          open('passive_plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# generate JS batches
import textwrap
def js(batch):
    lines = '\n'.join(
        "  ['%s',%s,%s,%s,%s]," % (p['des'], p['x'], p['y'], p['rot'], p['layer']) for p in batch)
    return """const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
%s
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = [];
for (const [des, x, y, rot, layer] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(layer);
  await a.done();
  n++;
}
return { placed: n, missing: miss, total: plan.length };
""" % lines

for i in range(0, len(plan), 28):
    open('s11_place_passives_%d.js' % (i // 28), 'w', encoding='utf-8').write(js(plan[i:i + 28]))
print('batches:', (len(plan) + 27) // 28)
