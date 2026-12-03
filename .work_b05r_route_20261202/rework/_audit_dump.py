import json, os, glob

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
for board, fn in patterns:
    hits = glob.glob(os.path.join(base, '**', fn), recursive=True)
    if not hits:
        print('MISSING', board, fn); continue
    path = hits[0]
    d = json.load(open(path, encoding='utf-8'))
    print('==', board, path, 'keys', list(d)[:10])
    comps = d.get('components') or d.get('result', {}).get('components')
    if not comps:
        print(' no components; top keys', list(d)); continue
    for c in comps:
        des = c.get('designator') or c.get('ref') or c.get('name')
        if des not in ('J1','J2','J3','J4'): continue
        pads = c.get('pads') or c.get('pins') or []
        print(' ', des, 'layer', c.get('layer'), 'pads', len(pads), 'keys', list(c)[:12])
        for p in pads:
            num = p.get('number') or p.get('padNumber') or p.get('name')
            net = p.get('net') or p.get('netName')
            if str(num) in [str(i) for i in range(50,59)] or str(num) in ('11',):
                print('   pin', num, 'net', net)
