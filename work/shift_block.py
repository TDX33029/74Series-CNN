import json,sys
src,dst,dy=sys.argv[1],sys.argv[2],float(sys.argv[3])
d=json.load(open(src,encoding='utf-8'))
n=0;skipped=[]
for c in d['components']:
    des=c['designator']
    pads=c.get('pads') or []
    if des.startswith('J') or des.startswith('LED') or not pads:
        continue
    if int(c.get('layer') or 1)!=1 and not any(p.get('layer')==12 for p in pads):
        skipped.append(des); continue          # back side: LED drivers, never move
    ys=[p['y'] for p in pads]
    if min(ys) <= 430.0 or max(ys) >= 2797.0:
        skipped.append(des); continue
    for p in pads:
        p['y']=round(p['y']+dy,4)
    bb=c.get('bbox')
    if bb:
        bb['minY']=round(bb['minY']+dy,4); bb['maxY']=round(bb['maxY']+dy,4)
    if 'y' in c and isinstance(c['y'],(int,float)): c['y']=round(c['y']+dy,4)
    n+=1
json.dump(d,open(dst,'w',encoding='utf-8'),ensure_ascii=False)
print('shifted',n,'front components by dy=',dy,'| kept back-side/edge:',len(skipped))
