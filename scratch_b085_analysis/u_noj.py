import json,collections
b=json.load(open('tools/B08_batch/data/B08-5_FC1_board.json',encoding='utf-8'))
cs={c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
us=[c for c in b['comps'] if c['des'].startswith('U')]
unets={c['des']:set(p['net'] for p in c['pins'] if p['net'] and p['net'].upper() not in SKIP) for c in us}
for d in ['U9005','U9123','U9124']:
    con=[]
    for c in us:
        if c['des']==d:continue
        sh=unets[d]&unets[c['des']]
        if sh:con.append((len(sh),c['des'],sorted(sh)[:4]))
    con.sort(reverse=True)
    print(d,'->',con[:12])
    print('   nets:',sorted(unets[d])[:20])
