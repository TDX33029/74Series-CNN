import json,sys
m=json.load(open(r'D:\Document\tempPrj\74Series-CNN\Simulation3\current_compat_intended.json',encoding='utf-8'))
pins=m['pins']; comps=m['comps']
for k,n in pins.items():
    if k.endswith('R4006.1') and 'B03-1' in k:
        ref=k.split('|',1)[1].rsplit('.',1)[0]
        print(k,n,comps.get(ref))
        # print all pins of this ref
        for kk,nn in pins.items():
            if kk.split('|',1)[1].rsplit('.',1)[0]==ref: print(' ',kk,nn)
