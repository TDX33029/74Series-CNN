import json
from collections import defaultdict
b=json.load(open('tools/B08_batch/data/B08-5_FC1_board.json',encoding='utf-8'))
cs={c['des']:c for c in b['comps']}
net2mem=defaultdict(list)
for d,c in cs.items():
    for p in c.get('pins',[]):
        n=p.get('net')
        if n: net2mem[n].append((d,p.get('n')))
leds=[d for d in cs if d.startswith('LED')]
qs=[d for d in cs if d.startswith('Q')]
rs=[d for d in cs if d.startswith('R') and not d.startswith('RP')]
rps=[d for d in cs if d.startswith('RP')]
print('LEDs',len(leds),'Q',len(qs),'R',len(rs),'RP',rps)
print('\n=== LED nets and connected Q/R/RP ===')
for d in sorted(leds):
    nets=set(p.get('net') for p in cs[d].get('pins',[]) if p.get('net'))
    conns=defaultdict(list)
    for n in nets:
        for (m,pin) in net2mem[n]:
            if m!=d: conns[m].append(pin)
    print(d,'nets=',sorted(nets))
    print('   ->',dict(conns))
