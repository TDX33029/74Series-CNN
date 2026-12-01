import json
p = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_build.json'
d = json.load(open(p, encoding='utf-8'))
for b in d['boards']:
    print('BOARD', b.get('name'), b.keys())
    comps = b.get('front', []) + b.get('back', [])
    for c in comps:
        ref = str(c.get('ref',''))
        if ref.startswith('U800') or 'OC' in str(c.get('net','')) or 'OC_LAST' in str(c):
            print(c)
    print('counts', len(b.get('front',[])), len(b.get('back',[])))
