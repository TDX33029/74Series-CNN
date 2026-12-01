import json
p = r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B06A_CONV2_build.json'
d = json.load(open(p, encoding='utf-8'))
for bi, b in enumerate(d['boards']):
    print('--- board', bi+1, b.get('src_boards'))
    for c in b.get('front', []) + b.get('back', []):
        ref = c.get('ref', '')
        if ref in ('U8004','U8005','U8006','U8007','U8008','U8009','U8011','U8012'):
            print(c)
    nets = b.get('nets', {})
    for net, pins in nets.items():
        if 'C2_OC' in net:
            print('NET', net, pins)
