import json,os,re
root=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth'
sp=json.load(open(os.path.join(root,'split_projects.json'),encoding='utf-8'))
tot=0; bad=[]
for g in sp:
    if not re.match(r'B(0[5-9]|1[0-3])A_',g): continue
    d=json.load(open(os.path.join(root,g+'_build.json'),encoding='utf-8'))
    for b in d['boards']:
        for e in (b.get('ext_conns') or []):
            tot+=1
            p=os.path.join(root,f'{g}_pcb_b{b["board"]}.json')
            lay=json.load(open(p,encoding='utf-8'))
            if not any(q['ref']==e['ref'] for q in lay['parts']):
                bad.append((g,b['board'],e['ref']))
print('ext headers total',tot)
print('missing in pcb layouts',len(bad))
for x in bad: print(x)
