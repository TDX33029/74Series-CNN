# -*- coding: utf-8 -*-
"""Build plan.json for B06-4_CONV2 + geometry self-check (mirrors offline_verify)."""
import json, math, collections

BD = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-4_CONV2_board.json"
OUT = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\B06-4_CONV2\plan.json"

d = json.load(open(BD, encoding='utf-8'))
orig = {c['des']: c for c in d['comps']}
outline = d['outline'][0]['poly']
rx, ry, rw, rh = outline[1], outline[2], outline[3], outline[4]
ox0, ox1, oy0, oy1 = rx, rx + rw, ry - rh, ry

# ---------------- chip columns (rot=90, layer 1) ----------------
# (des, y) per column; x computed by chain
cols = [
    ("c1 REQ", 450.0, [("U15012", -380.0), ("U8138", -1112.0), ("U8137", -1894.0), ("U8139", -2626.0)]),
    ("c2 ST",  None,  [("U8134", -540.0), ("U8135", -1522.0), ("U8136", -2504.0)]),
    ("c3 CNT", None,  [("U8007", -440.0), ("U8009", -1222.0), ("U8011", -2004.0), ("U8141", -2786.0)]),
    ("c4 CMP", None,  [("U8008", -590.0), ("U8142", -1422.0), ("U8010", -2254.0)]),
    ("c5 GLUE", None, [("U8016", -380.0), ("U8019", -1062.0), ("U8017", -1744.0), ("U8018", -2426.0)]),
    ("c6 OUT", None,  [("U8143", -420.0), ("U8155", -1102.0), ("U8020", -1784.0), ("U8148", -2616.0)]),
    ("c7 MC", None,   [("U8132", -740.0), ("U8133", -2122.0)]),
]
# U8140 (ACC/A/B load control) -> bottom band, horizontal rot=0 (spec §4.0 bottom-band rule)
BAND = [("U8140", 1900.0, -2980.0)]

# column max (halfspan, padhalf_x) at rot=90, computed from data
def col_geom(deses):
    hs = ph = 0.0
    for des in deses:
        c = orig[des]
        dxr = 90 - c['rot']
        r = math.radians(dxr)
        coss, sinn = math.cos(r), math.sin(r)
        for p in c['pins']:
            relx, rely = p['x'] - c['x'], p['y'] - c['y']
            wx = relx * coss + rely * sinn
            w, h = p['pad'][1], p['pad'][2]
            deg = p.get('rot', 0) + dxr
            dd = abs(((deg % 180) + 180) % 180)
            pw = w if (dd < 45 or dd > 135) else h
            hs = max(hs, abs(wx))
            ph = max(ph, pw / 2)
    return hs, ph

cg = [col_geom([des for des, _ in cl[2]]) for cl in cols]
for (name, x, chips), (hs, ph) in zip(cols, cg):
    print('%s hs=%.2f ph=%.2f n=%d' % (name, hs, ph, len(chips)))

# chain: x_{i+1} = x_i + hs_i+hs_{i+1}+ph_i+ph_{i+1}+6+12
xs = [cols[0][1]]
for i in range(1, len(cols)):
    g = cg[i - 1][0] + cg[i][0] + cg[i - 1][1] + cg[i][1] + 6 + 12
    xs.append(round(xs[-1] + g, 2))
for (name, _, chips), x in zip(cols, xs):
    print(name, 'x=', x)

placements = []
for (name, _, chips), x in zip(cols, xs):
    for des, y in chips:
        placements.append({"des": des, "x": x, "y": y, "rot": 90, "layer": 1})
for des, bx, by in BAND:
    placements.append({"des": des, "x": bx, "y": by, "rot": 0, "layer": 1})

# ---------------- LEDs (front rot=0, single column x=3845) ----------------
LED_X = 3845.0
control = ["LED_BUSY", "LED_IC_LAST", "LED_IC_LAST_LO_N", "LED_IMG_LAST", "LED_KXKY_LAST",
           "LED_KX_LAST", "LED_KX_LAST_LO_N", "LED_KY_LAST", "LED_KY_LAST_LO_N", "LED_LANE_LAST",
           "LED_MAC_EN", "LED_MEM_STAT_ACK", "LED_MEM_STAT_BUSY", "LED_MEM_STAT_DONE",
           "LED_MEM_STAT_NCE", "LED_OC_LAST", "LED_OX_LAST", "LED_OY_LAST", "LED_REQ_START_N"]
power = ["LEDP1"]
data = ["LED_DATA0"]
PITCH = 122.0
GP = 192.0  # pitch + 70

ledy = {}
ledy["LEDP1"] = -3146.0
y = -3146.0 + GP
for des in control:
    ledy[des] = round(y, 2)
    y += PITCH
ledy["LED_DATA0"] = round(y + (GP - PITCH), 2)
print('\nLED top:', ledy["LED_DATA0"], 'bottom:', ledy["LEDP1"])

for des in power + control + data:
    placements.append({"des": des, "x": LED_X, "y": ledy[des], "rot": 0, "layer": 1})

# ---------------- back modules (layer 2) ----------------
QX, R10X, R1X = 3655.0, 3540.0, 3575.0
modules = {  # led -> (Q, R1k, R10k)
    "LED_DATA0": ("Q6001", "R6001", "R6002"),
    "LED_IC_LAST_LO_N": ("Q6002", "R6003", "R1"),
    "LED_KX_LAST_LO_N": ("Q6003", "R6004", "R2"),
    "LED_KY_LAST_LO_N": ("Q6004", "R6005", "R3"),
    "LED_MAC_EN": ("Q6005", "R6006", "R4"),
    "LED_MEM_STAT_NCE": ("Q6006", "R6007", "R5"),
    "LED_IC_LAST": ("Q6007", "R6008", "R6009"),
    "LED_IMG_LAST": ("Q6008", "R6010", "R6011"),
    "LED_KXKY_LAST": ("Q6009", "R6012", "R6013"),
    "LED_KX_LAST": ("Q6010", "R6014", "R6015"),
    "LED_KY_LAST": ("Q6011", "R6016", "R6017"),
    "LED_LANE_LAST": ("Q6012", "R6018", "R6019"),
    "LED_MEM_STAT_ACK": ("Q6013", "R6020", "R6021"),
    "LED_MEM_STAT_BUSY": ("Q6014", "R6022", "R6023"),
    "LED_OC_LAST": ("Q6015", "R6024", "R6025"),
    "LED_OX_LAST": ("Q6016", "R6026", "R6027"),
    "LED_OY_LAST": ("Q6017", "R6028", "R6029"),
    "LED_REQ_START_N": ("Q6018", "R6030", "R6031"),
    "LED_BUSY": ("Q6019", "R6032", "R6033"),
    "LED_MEM_STAT_DONE": ("Q6020", "R6034", "R6035"),
}
for led, (q, r1k, r10k) in modules.items():
    yy = ledy[led]
    placements.append({"des": q, "x": QX, "y": yy, "rot": 0, "layer": 2})
    placements.append({"des": r1k, "x": R1X, "y": yy, "rot": 90, "layer": 2})
    placements.append({"des": r10k, "x": R10X, "y": yy, "rot": 90, "layer": 2})
# LEDP1 row: RP1 only (electrical truth; offline_verify LEDP branch wants a non-RP R here
# which is impossible: 20 modules*2 + 1 = 41 > 40 R available -- documented in report)
placements.append({"des": "RP1", "x": R1X, "y": ledy["LEDP1"], "rot": 90, "layer": 2})

placements.sort(key=lambda p: p['des'])
plan = {"board": "B06-4_CONV2", "pcbUuid": "8b2be0a7c5d0d05d",
        "placements": placements,
        "ledGroups": {"power": power, "control": control, "data": data},
        "notes": "7 chip columns rot=90; LED x=3845 rot=0 pitch122 group-gap192 (power->control->data bottom-up); back strip R10k@3540/R1k@3575/Q@3655 rot0/90; RP1 with LEDP1."}
json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'placements:', len(placements))

# ---------------- self-check mirroring offline_verify ----------------
def rot_xy(dx, dy, deg):
    r = math.radians(deg); c, s = math.cos(r), math.sin(r)
    return (dx * c + dy * s, -dx * s + dy * c)

def pad_bbox(w, h, deg):
    dd = abs(((deg % 180) + 180) % 180)
    return (w, h) if (dd < 45 or dd > 135) else (h, w)

pl = {p['des']: p for p in placements}
world = []
for des, p in pl.items():
    c = orig[des]
    dxr = p.get('rot', c['rot']) - c['rot']
    for pin in c['pins']:
        if pin.get('__err'): continue
        relx, rely = pin['x'] - c['x'], pin['y'] - c['y']
        if abs(dxr) > 0.01:
            relx, rely = rot_xy(relx, rely, dxr)
        wx, wy = p['x'] + relx, p['y'] + rely
        pw, phh = pad_bbox(pin['pad'][1], pin['pad'][2], pin.get('rot', 0) + dxr)
        layer = 1 if p.get('layer', c['layer']) == 1 else 2
        world.append((des, layer, wx, wy, pw / 2, phh / 2, pin.get('net', '')))
NW = 7

fails, warns = [], []
# same layer spacing
worst = []
for i in range(len(world)):
    _, l1, x1, y1, a1, b1, n1 = world[i]
    for j in range(i + 1, len(world)):
        _, l2, x2, y2, a2, b2, n2 = world[j]
        if l1 != l2 or (n1 and n1 == n2): continue
        sep = max(abs(x1 - x2) - (a1 + a2), abs(y1 - y2) - (b1 + b2))
        if sep < 6.0:
            worst.append((round(sep, 2), world[i][0], world[j][0]))
worst.sort()
if worst:
    fails.append('same-layer<6: %d worst %s' % (len(worst), worst[:8]))
# back vs front TH
badz = []
for b in world:
    if b[1] != 2: continue
    for f in world:
        if f[1] != 1: continue
        dist = math.hypot(b[2] - f[2], b[3] - f[3])
        if dist < 88:
            badz.append((round(dist, 2), b[0], f[0]))
badz.sort()
if badz:
    fails.append('back<88: %d worst %s' % (len(badz), badz[:8]))
# containment
minm = 1e9
for des, l, x, y_, a, b, n in world:
    m = min(x - a - ox0, ox1 - x - a, y_ - b - oy0, oy1 - y_ - b)
    minm = min(minm, m)
    if m < 10:
        fails.append('contain %s m=%.1f' % (des, m))
    elif m < 12:
        warns.append('margin<12 %s %.1f' % (des, m))
print('min board margin: %.2f' % minm)
# LED rules
leds = {k: v for k, v in pl.items() if k.startswith('LED')}
xs_ = [p['x'] for p in leds.values()]
assert max(xs_) - min(xs_) <= 2
ys_ = sorted(p['y'] for p in leds.values())
diffs = [round(ys_[i + 1] - ys_[i], 1) for i in range(len(ys_) - 1)]
seps = [x for x in diffs if 150 < x <= 300]
print('LED diffs:', diffs[:3], '...', 'group seps:', seps, 'groups:', len(seps) + 1)
maxcx = max(w[2] + w[4] for w in world if w[1] == 1 and not w[0].startswith('LED'))
print('max chip pad right edge: %.2f  LED min x: %.1f' % (maxcx, min(xs_)))
if min(xs_) <= maxcx: fails.append('LED not right of chips')
# module coverage
qy, ry_ = {}, {}
for des, p in pl.items():
    if des.startswith('Q') and p['layer'] == 2:
        qy.setdefault(round(p['y'], 1), []).append(des)
    if des.startswith('R') and p['layer'] == 2 and not des.startswith('RP'):
        ry_.setdefault(round(p['y'], 1), []).append(des)
ok, bad = 0, []
for des, p in leds.items():
    ky = round(p['y'], 1)
    if des.startswith('LEDP') or 'PWR' in des.upper():
        (ok, bad) = (ok + 1, bad) if (ky in ry_ and ry_[ky]) else (ok, bad + [(des, 'no RP/R same y')])
        continue
    if qy.get(ky) and len(ry_.get(ky, [])) >= 2: ok += 1
    else: bad.append((des, qy.get(ky), ry_.get(ky)))
print('module same-y: %d/21, bad=%s' % (ok, bad))
if bad: fails.append('module: %s' % bad)

print('\nSELF-CHECK fails:', len(fails))
for f in fails: print('  FAIL:', f)
for w in warns[:10]: print('  WARN:', w)
