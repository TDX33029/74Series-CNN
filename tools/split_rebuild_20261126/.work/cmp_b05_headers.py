import json
p=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B05A_POOL1_build.json'
d=json.load(open(p,encoding='utf-8'))
sets=[]
for b in d['boards']:
    for e in (b.get('ext_conns') or []):
        ref=e['ref']
        s={n for n,ps in b['nets'].items() for r,pin in ps if r==ref and n not in ('GND','+5V','+VLED')}
        sets.append(s); print(ref,len(s))
u=set().union(*sets)
print('union',len(u),'common',len(set.intersection(*sets)))
print('only1',sorted(sets[0]-sets[1]))
print('only2',sorted(sets[1]-sets[0]))
