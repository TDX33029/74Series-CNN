import json, math, sys
dump = json.load(open(sys.argv[1], encoding='utf-8'))
LOCK = {'U7085','U7064','U7067','U7186','U7086','U7087','U7088'}

def seg_seg_dist(p1,p2,q1,q2):
    def dot(a,b): return a[0]*b[0]+a[1]*b[1]
    def sub(a,b): return (a[0]-b[0],a[1]-b[1])
    def add(a,b): return (a[0]+b[0],a[1]+b[1])
    def mul(a,t): return (a[0]*t,a[1]*t)
    def cps(p,a,b):
        ab=sub(b,a); L=dot(ab,ab)
        if L<1e-12: return a
        t=max(0.0,min(1.0,dot(sub(p,a),ab)/L)); return add(a,mul(ab,t))
    def cross(a,b): return a[0]*b[1]-a[1]*b[0]
    r=sub(p2,p1); s=sub(q2,q1); den=cross(r,s)
    if abs(den)>1e-12:
        t=cross(sub(q1,p1),s)/den; u=cross(sub(q1,p1),r)/den
        if 0<=t<=1 and 0<=u<=1: return 0.0
    return min([math.dist(p,cps(p,q1,q2)) for p in (p1,p2)] +
               [math.dist(q,cps(q,p1,p2)) for q in (q1,q2)])

# geom: dict(type,seg,r,cx,cy,w,h,shape)
def pad_geom(p):
    pa=p.get('pad') or []; shape=pa[0]; w=float(pa[1]); h=float(pa[2])
    rot=float(p.get('rot',p.get('rotation',0)))%180
    if abs(rot-90)<45: w,h=h,w
    cx,cy=float(p['x']),float(p['y'])
    d=dict(shape=shape,w=w,h=h,cx=cx,cy=cy)
    if shape=='OVAL':
        d['type']='STAD'; d['r']=min(w,h)/2.0; half=abs(w-h)/2.0
        d['seg']=((cx-half,cy),(cx+half,cy)) if w>=h else ((cx,cy-half),(cx,cy+half))
    elif shape=='ELLIPSE':
        d['type']='CIRC'; d['r']=max(w,h)/2.0  # circumcircle (conservative for ellipse)
    else:
        d['type']='RECT'
    return d

def rect_of(a): return (a['cx']-a['w']/2, a['cy']-a['h']/2, a['cx']+a['w']/2, a['cy']+a['h']/2)
def pt_rect_dist(px,py,R):
    x0,y0,x1,y1=R; dx=max(x0-px,0,px-x1); dy=max(y0-py,0,py-y1); return math.hypot(dx,dy)
def seg_rect_dist(seg,R):
    (x0,y0),(x1,y1)=seg; best=1e9
    for k in range(21):
        t=k/20; px=x0+(x1-x0)*t; py=y0+(y1-y0)*t
        best=min(best,pt_rect_dist(px,py,R))
    return best

def real_gap(a,b):
    ta,tb=a['type'],b['type']
    if ta=='STAD' and tb=='STAD': return seg_seg_dist(*a['seg'],*b['seg'])-a['r']-b['r']
    if ta=='STAD' and tb=='CIRC': return seg_seg_dist(*a['seg'],(b['cx'],b['cy']),(b['cx'],b['cy']))-a['r']-b['r']
    if ta=='CIRC' and tb=='STAD': return seg_seg_dist((a['cx'],a['cy']),(a['cx'],a['cy']),*b['seg'])-a['r']-b['r']
    if ta=='CIRC' and tb=='CIRC': return math.hypot(a['cx']-b['cx'],a['cy']-b['cy'])-a['r']-b['r']
    if ta=='STAD' and tb=='RECT': return seg_rect_dist(a['seg'],rect_of(b))-a['r']
    if ta=='RECT' and tb=='STAD': return seg_rect_dist(b['seg'],rect_of(a))-b['r']
    if ta=='CIRC' and tb=='RECT': return pt_rect_dist(a['cx'],a['cy'],rect_of(b))-a['r']
    if ta=='RECT' and tb=='CIRC': return pt_rect_dist(b['cx'],b['cy'],rect_of(a))-b['r']
    if ta=='RECT' and tb=='RECT':
        A,B=rect_of(a),rect_of(b)
        return math.hypot(max(0,B[0]-A[2],A[0]-B[2]),max(0,B[1]-A[3],A[1]-B[3]))

pads=[]
for c in dump['comps']:
    if c.get('layer')!=1: continue
    for p in c.get('pins',[]):
        pads.append(dict(des=c['des'],pin=str(p.get('n')),net=p.get('net',''),g=pad_geom(p)))

res=[]
for i in range(len(pads)):
    for j in range(i+1,len(pads)):
        d1,d2=pads[i],pads[j]
        if d1['des']==d2['des']: continue
        if d1['net'] and d1['net']==d2['net']: continue
        a,b=d1['g'],d2['g']
        dxo=max(0.0,abs(a['cx']-b['cx'])-(a['w']+b['w'])/2)
        dyo=max(0.0,abs(a['cy']-b['cy'])-(a['h']+b['h'])/2)
        box=math.hypot(dxo,dyo)
        real=real_gap(a,b)
        res.append(dict(real=real,box=box,d1=d1['des'],p1=d1['pin'],d2=d2['des'],p2=d2['pin'],
                        dxo=dxo,dyo=dyo,sh1=a['shape'],sh2=b['shape'],
                        xy1=(round(a['cx']),round(a['cy'])),xy2=(round(b['cx']),round(b['cy']))))
res.sort(key=lambda x:x['real'])
print('U-U pairs only, real-shape min clearance:')
uu=[r for r in res if r['d1'].startswith('U') and r['d2'].startswith('U')]
for r in uu[:15]:
    lk='LOCK' if (r['d1'] in LOCK or r['d2'] in LOCK) else ''
    print('  %7.2f %s_%s(%s) <-> %s_%s(%s) box=%5.2f @%s/%s %s'%(
        r['real'],r['d1'],r['p1'],r['sh1'],r['d2'],r['p2'],r['sh2'],r['box'],r['xy1'],r['xy2'],lk))
print('\nmin real U-U=',round(uu[0]['real'],2),'mil  min box U-U=',round(min(r['box'] for r in uu),2))
lv=[r for r in uu if (r['d1'] in LOCK)!=(r['d2'] in LOCK)]
lv.sort(key=lambda x:x['real'])
print('left-vs-locked real min=',round(lv[0]['real'],2),'mil',lv[0]['d1'],lv[0]['d2'])
