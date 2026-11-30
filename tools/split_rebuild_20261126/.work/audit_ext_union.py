import json,os,re
root=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth'
sp=json.load(open(os.path.join(root,'split_projects.json'),encoding='utf-8'))
for g in sorted(sp):
    if not re.match(r'B(0[5-9]|1[0-3])A_',g): continue
    d=json.load(open(os.path.join(root,g+'_build.json'),encoding='utf-8'))
    sets=[]; refs=[]
    for b in d['boards']:
        for e in (b.get('ext_conns') or []):
            ref=e['ref']; refs.append((b['board'],ref))
            s={n for n,ps in b['nets'].items() for r,pin in ps if r==ref and n not in ('GND','+5V','+VLED','+3V3','VCC','VDD')}
            sets.append(s)
    u=set().union(*sets) if sets else set()
    print(g,'headers',len(refs),refs,'union',len(u))
