import json
d=json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\B05A_POOL1_build.json',encoding='utf-8'))
for b in d['boards']:
    for e in (b.get('ext_conns') or []):
        ref=e['ref']
        pins=sorted([(int(p),n) for n,ps in b['nets'].items() for r,p in ps if r==ref])
        print('board',b['board'],ref,'pins',len(pins))
        for p,n in pins:
            print(' ',p,n)
        print()
