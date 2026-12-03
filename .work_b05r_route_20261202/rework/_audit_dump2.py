import json, os, glob, re

base = r'D:\Document\tempPrj\74Series-CNN\.work_b05r_route_20261202'
patterns = [
    ('B05A-1', 'B05A-1_POOL1_PCB.json'),
    ('B07A-1', 'B07A-1_POOL2_PCB.json'),
    ('B08A-1', 'B08A-1_FC1_PCB.json'),
    ('B09A-12', 'B09A-12_FC2_PCB.json'),
    ('B10A-1', 'B10A-1_ARGMAX_PCB.json'),
    ('B10A-2', 'B10A-2_ARGMAX_PCB.json'),
    ('B10A-3', 'B10A-3_ARGMAX_PCB.json'),
]

def load_first(path):
    text = open(path, encoding='utf-8', errors='replace').read()
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(text.lstrip())
    return obj

POWER = {'GND', '+5V', '+VLED', 'VCC', 'VDD', '5V', 'GNDA', 'GNDD'}

for board, fn in patterns:
    hits = glob.glob(os.path.join(base, '**', fn), recursive=True)
    if not hits:
        print('MISSING', board, fn); continue
    path = hits[0]
    d = load_first(path)
    print('==', board)
    comps = d.get('components') or d.get('result', {}).get('components') or []
    for c in comps:
        des = c.get('designator') or c.get('ref') or c.get('name')
        if des not in ('J1','J2','J3','J4'): continue
        pads = c.get('pads') or c.get('pins') or []
        sig = []
        for p in pads:
            num = str(p.get('number') or p.get('padNumber') or p.get('name') or '')
            net = p.get('net') or p.get('netName') or ''
            if not num.isdigit(): continue
            if net in POWER: continue
            if net.startswith('SPARE') or net == '' or net is None: continue
            sig.append((int(num), net))
        print(' ', des, 'layer', c.get('layer'), 'signals', len(sig))
        print('   ' + ' | '.join('%d:%s' % (n, net) for n, net in sorted(sig)))
