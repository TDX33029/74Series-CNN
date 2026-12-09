#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 r34后：两处Clearance(信号线贴GND孔)离线探三/四段H/45绕线。只读。"""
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
m={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    m['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
def path_bad(net,lay,pts,W,model):
    out=[]
    for i in range(len(pts)-1):
        out.append(S(net,lay,pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1],W,model))
    return out
def find(prefix):
    hits=[l for l in snap['copper']['lines'] if str(l.get('primitiveId') or '').startswith(prefix)]
    return hits
for pref in ['c0b11a3b31cc5f1e','1f29936f5101bfc4']:
    hits=find(pref)
    print('=== %s hits=%d ==='%(pref,len(hits)))
    for h in hits:
        print(' ',h.get('primitiveId'),h.get('net'),'L%s'%h.get('layer'),
          (round(float(h['startX']),3),round(float(h['startY']),3)),'->',
          (round(float(h['endX']),3),round(float(h['endY']),3)),'w=',h.get('lineWidth') or h.get('width'))

# H_A12: 竖线 x=3362.21 A(-2542.17)->B(-2417.91) L2 net /B12_S10_TOP_IO/H_A12
print('\n--- H_A12 探针 (删原线模型) ---')
pid=[str(l.get('primitiveId') or '') for l in snap['copper']['lines']
     if str(l.get('primitiveId') or '').startswith('c0b11a3b31cc5f1e')][0]
tr=[t for t in m['tracks'] if True]
idx=[i for i,l in enumerate(snap['copper']['lines']) if str(l.get('primitiveId') or '')==pid]
print('idx',idx)
mH={'tracks':[t for i,t in enumerate(m['tracks']) if i not in idx],'pads':m['pads'],'vias':m['vias'],'holes':m['holes'],'box':m['box']}
orig=snap['copper']['lines'][idx[0]]
Ax,Ay=float(orig['startX']),float(orig['startY']); Bx,By=float(orig['endX']),float(orig['endY'])
print('A=(%.3f,%.3f) B=(%.3f,%.3f) W=%s layer=%s net=%s'%(Ax,Ay,Bx,By,orig.get('lineWidth') or orig.get('width'),orig.get('layer'),orig.get('net')))
netH=orig.get('net'); layH=orig.get('layer'); WH=float(orig.get('lineWidth') or orig.get('width') or 10)
print('orig bad:',S(netH,layH,Ax,Ay,Bx,By,WH,mH))
for d in (2,3,4,5,6,8,10):
    # A斜向西偏d -> 竖直 -> 斜回B
    pts=[(Ax,Ay),(Ax-d,Ay+d),(Ax-d,By-d),(Bx,By)]
    bad=path_bad(netH,layH,pts,WH,mH)
    print(' WEST d=%d %s'%(d,bad))
    # 先直行到孔y前再偏
    ky=-2488.3
    pts2=[(Ax,Ay),(Ax,ky-d),(Ax-d,ky),(Ax-d,ky+10),(Ax,ky+d+10),(Bx,By)]
    bad2=path_bad(netH,layH,pts2,WH,mH)
    print(' WEST-mid d=%d %s'%(d,bad2))
    # 向南绕(孔在北侧? 孔y=-2488.3在A(-2542)与B(-2417)之间, 东侧x=3380)
    pts3=[(Ax,Ay),(Ax+d,Ay+d),(Ax+d,By-d),(Bx,By)]
    print(' EAST d=%d %s'%(d,path_bad(netH,layH,pts3,WH,mH)))

print('\n--- ADDR13 探针 ---')
pid2=[str(l.get('primitiveId') or '') for l in snap['copper']['lines']
     if str(l.get('primitiveId') or '').startswith('1f29936f5101bfc4')][0]
idx2=[i for i,l in enumerate(snap['copper']['lines']) if str(l.get('primitiveId') or '')==pid2]
mA={'tracks':[t for i,t in enumerate(m['tracks']) if i not in idx2],'pads':m['pads'],'vias':m['vias'],'holes':m['holes'],'box':m['box']}
orig2=snap['copper']['lines'][idx2[0]]
Ax,Ay=float(orig2['startX']),float(orig2['startY']); Bx,By=float(orig2['endX']),float(orig2['endY'])
print('A=(%.3f,%.3f) B=(%.3f,%.3f) W=%s layer=%s net=%s'%(Ax,Ay,Bx,By,orig2.get('lineWidth') or orig2.get('width'),orig2.get('layer'),orig2.get('net')))
netA=orig2.get('net'); layA=orig2.get('layer'); WA=float(orig2.get('lineWidth') or orig2.get('width') or 10)
hx,hy=3420.0,-1428.3
print('orig bad:',S(netA,layA,Ax,Ay,Bx,By,WA,mA))
for d in (1,2,3,4,5,6,8,10):
    # 孔附近南偏(S=Ay-d): H到(hx-d,Ay) 斜(hx,Ay-d) H(hx+d,Ay-d) 斜(hx+2d,Ay) H到B
    pts=[(Ax,Ay),(hx-d,Ay),(hx,Ay-d),(hx+d,Ay-d),(hx+2*d,Ay),(Bx,By)]
    print(' SOUTH d=%d %s'%(d,path_bad(netA,layA,pts,WA,mA)))
    # 孔附近北偏(N=Ay+d)
    pts2=[(Ax,Ay),(hx-d,Ay),(hx,Ay+d),(hx+d,Ay+d),(hx+2*d,Ay),(Bx,By)]
    print(' NORTH d=%d %s'%(d,path_bad(netA,layA,pts2,WA,mA)))
    # 全程偏: A->斜->H->斜->B (两端各45)
    pts3=[(Ax,Ay),(Ax+d,Ay-d),(Bx-d,By-d),(Bx,By)]
    print(' FULLS d=%d %s'%(d,path_bad(netA,layA,pts3,WA,mA)))
    pts4=[(Ax,Ay),(Ax+d,Ay+d),(Bx-d,By+d),(Bx,By)]
    print(' FULLN d=%d %s'%(d,path_bad(netA,layA,pts4,WA,mA)))
