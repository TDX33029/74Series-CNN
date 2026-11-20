import re
from collections import defaultdict

P = r'D:\Document\tempPrj\74Series-CNN\netlist_compare_v2\jlc_netlists\B06-2_CONV2__S08_Conv2.net'
txt = open(P, encoding='utf-8', errors='replace').read()

# component blocks: [ ... DESIGNATOR ... FOOTPRINT ... PARTTYPE ... ]
blocks = txt.split('[')
part = {}
for b in blocks[1:]:
    lines = [l.strip() for l in b.splitlines()]
    if 'DESIGNATOR' in lines:
        i = lines.index('DESIGNATOR')
        des = lines[i+1] if i+1 < len(lines) else ''
        ft = lines[lines.index('FOOTPRINT')+1] if 'FOOTPRINT' in lines else ''
        pt = lines[lines.index('PARTTYPE')+1] if 'PARTTYPE' in lines else ''
        part[des] = (pt, ft)

print('=== components in netlist (%d) ===' % len(part))
for des, (pt, ft) in sorted(part.items()):
    print(des, pt, ft)

# net section: after component blocks, entries like
# ( netname
#   U8052-1 ...
# )
nets = defaultdict(list)
m = re.findall(r'\(\s*([^\s(]+)\s*\n(.*?)\)', txt, re.S)
for name, body in m:
    for tok in body.split():
        if '-' in tok:
            d_, p_ = tok.rsplit('-', 1)
            nets[name].append((d_, p_))

print()
print('=== nets (%d) ===' % len(nets))
pwrs = {'GND','VCC','+5V','+VLED','+3V','+3.3V'}
sig = {k: v for k, v in nets.items() if k not in pwrs}
for name in sorted(sig):
    print(name, '->', ' '.join('%s.%s' % (d, p) for d, p in sig[name]))
