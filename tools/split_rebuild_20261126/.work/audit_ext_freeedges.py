import json,os,re
root=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth'
sp=json.load(open(os.path.join(root,'split_projects.json'),encoding='utf-8'))
for g in sorted(sp):
    if not re.match(r'B(0[5-9]|1[0-3])A_',g): continue
    build=json.load(open(os.path.join(root,g+'_build.json'),encoding='utf-8'))
    for b in build['boards']:
        ext=[x['ref'] for x in (b.get('ext_conns') or [])]
        if not ext: continue
        n=b['board']; p=os.path.join(root,f'{g}_connmap_b{n}.json')
        cm=json.load(open(p,encoding='utf-8'))
        def spare(side):
            vals=[]
            for c in ('J1','J2') if side=='up' else ('J3','J4'):
                vals += list(cm[side][c].values())
            sig=[v for v in vals if v not in ('GND','+5V','+VLED')]
            return sum(1 for v in sig if v.startswith('SPARE_')), len(sig)
        print(g,b['board'],ext,'up spare',spare('up'),'dn spare',spare('dn'))
