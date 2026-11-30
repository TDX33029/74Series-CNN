import json
p=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B04R_build.json'
d=json.load(open(p,encoding='utf-8'))
for b in d['boards']:
    refs=[]
    for n,ps in b['nets'].items():
        for r,pin in ps:
            if r.startswith('J'):
                refs.append(r)
    print('board',b['board'],'Jrefs',sorted(set(refs)))
    for ref in sorted(set(refs)):
        sig=sorted({n for n,ps in b['nets'].items() for r,pin in ps if r==ref and n not in ('GND','+5V','+VLED')})
        print(' ',ref,len(sig),sig[:6])
