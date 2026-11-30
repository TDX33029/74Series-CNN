import json,glob,os,re
root=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth'
sp=json.load(open(os.path.join(root,'split_projects.json'),encoding='utf-8'))
for g in sorted(sp):
    if not re.match(r'B(0[5-9]|1[0-3])A_',g): continue
    build=json.load(open(os.path.join(root,g+'_build.json'),encoding='utf-8'))
    for b in build['boards']:
        n=b['board']; p=os.path.join(root,f'{g}_pcb_b{n}.json')
        if not os.path.exists(p): print('MISS',g,n); continue
        d=json.load(open(p,encoding='utf-8')); ps=d['parts']
        maxr=max([q['x']+q['w']/2 for q in ps] or [0])
        collide=[q['ref'] for q in ps if q['x']-q['w']/2 < 215]
        ic=[q for q in ps if q['ref'].startswith('U')]
        icmax=max([q['x']+q['w']/2 for q in ic] or [0])
        print(f'{g} b{n}: n={len(ps)} maxr={maxr:.0f} icmax={icmax:.0f} collide={len(collide)} {collide[:6]}')
