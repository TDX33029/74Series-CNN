import json
from collections import defaultdict
b=json.load(open('tools/B08_batch/data/B08-5_FC1_board.json',encoding='utf-8'))
cs={c['des']:c for c in b['comps']}
net2mem=defaultdict(list)
for d,c in cs.items():
    for p in c.get('pins',[]):
        n=p.get('net')
        if n: net2mem[n].append((d,p.get('n')))
def connected_to(d):
    nets=set(p.get('net') for p in cs[d].get('pins',[]) if p.get('net'))
    out=defaultdict(list)
    for n in nets:
        for (m,pin) in net2mem[n]:
            if m!=d: out[m].append((pin,n))
    return out
for d in sorted([x for x in cs if x.startswith('Q')]):
    con=connected_to(d)
    rlist=sorted([m for m in con if m.startswith('R') and not m.startswith('RP')])
    leds=sorted([m for m in con if m.startswith('LED')])
    others=sorted([m for m in con if not m.startswith('R') and not m.startswith('LED') and not m.startswith('Q')])
    print(f'{d}: LED={leds} R={rlist} other={others[:5]}')
print('--- R details (their other connections) ---')
for d in sorted([x for x in cs if x.startswith('R') and not x.startswith('RP')]):
    con=connected_to(d)
    print(f'{d}: Q={sorted([m for m in con if m.startswith("Q")])} LED={sorted([m for m in con if m.startswith("LED")])} other={sorted([m for m in con if not m.startswith("Q") and not m.startswith("LED") and not m.startswith("R")])[:6]}')
