import sys,json,collections,math
sys.path.insert(0,'.work_subA_v41')
from lib import *

color=json.load(open('.work_subA_v41/color.json'))
color={k:int(v) for k,v in color.items()}
U=u_assign(color); REQ=compute_req(color,U)
lane={}
for L in range(6):
    ks=[k for k in keys if color[k]==L]
    lane.update(layer_lane(ks,REQ))

def emit_net(k):
    v=NETS[k]; h=lane[k]; y_lane=BAND_TOP+h; y_f=BAND_TOP+h-SMIN
    segs=[]; ends=[]
    for i,t in enumerate(v):
        x_t=U[(k,i)]; c=t['ch']; lc,rc=chan_cols(c)
        xp,yp=t['x'],t['y']; row=t['row']
        # escape direction (pad column side)
        sgn = 1.0 if t['wall']=='L' else -1.0
        d0=abs(x_t-xp)
        y_diag=yp+d0
        # fillet direction: minimize D
        dplus = (x_t-lc) if lc is not None and x_t>lc+1 else None
        dminus= (rc-x_t) if rc is not None and x_t<rc-1 else None
        cands=[]
        if dplus is not None: cands.append((dplus,1.0))
        if dminus is not None: cands.append((dminus,-1.0))
        if not cands: cands=[(0.0,1.0)]
        D,fd=min(cands,key=lambda z:z[0])
        if h-SMIN < D+CLR_HF-1e-9:
            return None,'REQviol'
        xe=x_t+fd*SMIN
        segs.append((0,xp,yp,x_t,y_diag))
        if abs(y_diag-y_f)>1e-9:
            segs.append((0,x_t,y_diag,x_t,y_f))
        segs.append((0,x_t,y_f,xe,y_lane))
        ends.append(xe)
    # run segment(s): one horizontal across min..max
    xmin,xmax=min(ends),max(ends)
    if xmax-xmin>1e-6:
        segs.append((0,xmin,y_lane,xmax,y_lane))
    return segs,None

plan=[]
fails=collections.Counter()
for k in keys:
    segs,err=emit_net(k)
    if err or segs is None:
        fails[err]+=1
        plan.append({"net":k,"width":6,"lines":[],"vias":[],"failed":True})
        continue
    lines=[{"Layer":color[k],"X1":round(a[1],3),"Y1":round(a[2],3),"X2":round(a[3],3),"Y2":round(a[4],3)} for a in segs]
    plan.append({"net":k,"width":6,"lines":lines,"vias":[],"failed":False})
for p in ['GND','+5V','+VLED']:
    plan.append({"net":p,"width":6,"lines":[],"vias":[],"failed":True})
json.dump(plan,open('.work_subA_v41/subA_plan_v1.json','w',encoding='utf-8'),ensure_ascii=False)
print('emitted',len([1 for x in plan if not x['failed']]),'failed',dict(fails))
