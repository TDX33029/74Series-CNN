"""Corrected widest-path analysis: source point chosen inside main plane near connector,
destination point chosen as nearest plane-connected pixel to each load pin.
Run: python -I corrected_paths.py --masks ... --probe ... --out ...
"""
import argparse,json,os,math
import numpy as np,cv2
AP=argparse.ArgumentParser()
AP.add_argument("--masks",required=True);AP.add_argument("--probe",required=True)
AP.add_argument("--power",required=True);AP.add_argument("--out",required=True)
AP.add_argument("--res",type=float,default=0.05)
a=AP.parse_args()
RES=a.res;masks=np.load(a.masks);names=['Top','Inner1','Inner2','Inner3','Inner4','Bottom']
X0,Y0=0.,-81.999;H,W=masks.shape[1:]
probe=json.load(open(a.probe,encoding='utf-8',errors='replace'))
power=json.load(open(a.power,encoding='utf-8'))
fi={n:i for i,n in enumerate(probe['pins']['fields'])}
rows=probe['pins']['rows']
def px(x,y):return int(round((x-X0)/RES)),int(round((y-Y0)/RES))

MAIN={};EDT={}
for n in names:
    mm=masks[names.index(n)].astype(np.uint8)
    nl,lab,st,_=cv2.connectedComponentsWithStats(mm,8)
    main=1+int(np.argmax(st[1:,4]))
    MAIN[n]=(mm==0).astype(np.uint8)  # placeholder
    MAIN[n]=(lab==main).astype(np.uint8)
    EDT[n]=cv2.distanceTransform(MAIN[n],cv2.DIST_L2,5)*RES

def nearest_inside(n,x,y,r=3.0):
    """find pixel of main plane nearest to (x,y) within r mm"""
    cx,cy=px(x,y);rr=int(r/RES)
    x0,x1=max(0,cx-rr),min(W,cx+rr+1);y0,y1=max(0,cy-rr),min(H,cy+rr+1)
    sub=MAIN[n][y0:y1,x0:x1]
    ys,xs=np.nonzero(sub)
    if not len(xs):return None
    d=np.hypot((x0+xs)*RES+X0-x,(y0+ys)*RES+Y0-y)
    k=int(np.argmin(d))
    return (x0+xs[k],y0+ys[k]),round(float(d[k]),3)

def widest(n,s,d,steps=(0.1,0.2,0.25,0.3,0.4,0.5,0.6,0.75,1,1.25,1.5,2,3,5)):
    dd=EDT[n]
    x0,y0=s;x1,y1=d
    for t in reversed(steps):
        mask=(dd>=t).astype(np.uint8)
        nl,lab,st,_=cv2.connectedComponentsWithStats(mask,8)
        if lab[y0,x0] and lab[y0,x0]==lab[y1,x1]:return t
    return 0

out={}
connxy={'+5V':(3.811,-75.311),'+VLED':(3.811,-80.391),'GND':(3.811,-77.851)}
for net,planes in power['inferred_planes'].items():
    sx,sy=connxy[net]
    loads=[]
    seen=set()
    for r in rows:
        if r[fi['NET_NAME']]!=net or r[fi['PIN_NAME']].startswith('J20101'):continue
        key=(r[fi['PIN_NAME']],r[fi['PIN_X']],r[fi['PIN_Y']])
        if key in seen:continue
        seen.add(key)
        x,y=r[fi['PIN_X']]*0.0254,r[fi['PIN_Y']]*0.0254
        rec=dict(pin=r[fi['PIN_NAME']],x=round(x,3),y=round(y,3),widths={})
        for n in planes:
            spt,sd=nearest_inside(n,sx,sy)
            dpt,dd=nearest_inside(n,x,y)
            if spt is None or dpt is None:
                rec['widths'][n]=None
            else:
                rec['widths'][n]=widest(n,spt,dpt)
                rec.setdefault('offsets',{})[n]=[sd,dd]
        loads.append(rec)
    out[net]=dict(source=[sx,sy],loads=loads)
    vals={n:[q['widths'][n] for q in loads if q['widths'][n] is not None] for n in planes}
    print('===',net,'loads',len(loads))
    for n in planes:
        v=vals[n]
        print(' ',n,'min',min(v),'median',sorted(v)[len(v)//2],'<0.5',sum(1 for q in v if q<0.5),
              '<1',sum(1 for q in v if q<1),'<2',sum(1 for q in v if q<2))
    for q in loads:
        if q['widths'] and min([x for x in q['widths'].values() if x is not None])<0.5:
            print('  NARROW',q)

json.dump(out,open(a.out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',a.out)
