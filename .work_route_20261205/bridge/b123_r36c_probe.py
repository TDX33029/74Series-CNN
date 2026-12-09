#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 r36c：ADDR13新路径六段离线终验(删1c0615中段+06db合并段模型),只读。"""
import json, os, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B12-3_HOSTIO_snap_now.json',encoding='utf-8'))
for c in snap['components']:
    for p in c.get('pads') or []:
        sh=p.get('shape') or []
        if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
            if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
            else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])
base=X.build(snap)
DEL=[(2520.474,-1420.036,3434.071,-1420.036),(3434.071,-1420.036,3474.634,-1460.602)]
def isdel(l):
    try: a=(float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY']))
    except Exception: return False
    return (l.get('net') or '')=='ADDR13' and l.get('layer')==18 and any(abs(a[0]-n[0])<0.6 and abs(a[1]-n[1])<0.6 and abs(a[2]-n[2])<0.6 and abs(a[3]-n[3])<0.6 for n in DEL)
hits=[str(l.get('primitiveId') or '') for l in snap['copper']['lines'] if isdel(l)]
print('del hits:',len(hits),[h[:16] for h in hits])
for l in snap['copper']['lines']:
    if isdel(l): print(' DEL',str(l.get('primitiveId') or '')[:16],(round(float(l['startX']),3),round(float(l['startY']),3)),'->',(round(float(l['endX']),3),round(float(l['endY']),3)))
keep=[]
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    if isdel(ln): continue
    keep.append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
m={'tracks':keep,'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
NEW=[(2520.474,-1420.036,2493.474,-1447.036),
     (2493.474,-1447.036,3414.000,-1447.036),
     (3414.000,-1447.036,3420.000,-1453.036),
     (3420.000,-1453.036,3426.000,-1453.036),
     (3426.000,-1453.036,3446.530,-1432.500),
     (3446.530,-1432.500,3474.634,-1460.602)]
for i,(x1,y1,x2,y2) in enumerate(NEW):
    for ex in (0.5,0.0):
        b=X.seg_bad(m,'ADDR13',18,x1,y1,x2,y2,10.0,extra=ex)
        print(' seg%d extra=%.1f dx=%.2f dy=%.2f bad=%s'%(i+1,ex,x2-x1,y2-y1,b))
    m['tracks'].append(('ADDR13',18,x1,y1,x2,y2,10.0))
print('done')
