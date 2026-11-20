import json, math
D=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_4_work/s02_dump.json',encoding='utf-8'))
cs={c['des']:c for c in D['comps']}

def rot90_offsets(des):
    c=cs[des]; out=[]
    for p in c['pins']:
        dx=p['x']-c['x']; dy=p['y']-c['y']
        ndx,ndy=-dy,dx
        sh=p['pad']; kind=sh[0]
        if kind=='RECT': w,h=sh[2],sh[1]
        elif kind=='OVAL': w,h=sh[2],sh[1]
        else: w=h=sh[1]; kind='C'
        out.append((round(ndx,2),round(ndy,2),kind,w,h))
    return out

def pad_dist(p1,p2):
    dx=abs(p2[0]-p1[0]); dy=abs(p2[1]-p1[1])
    k1,k2=p1[2],p2[2]
    if k1=='C' and k2=='C':
        return math.hypot(dx,dy)-p1[3]/2-p2[3]/2
    if k1=='R' and k2=='R':
        ox=max(dx-(p1[3]+p2[3])/2,0); oy=max(dy-(p1[4]+p2[4])/2,0)
        return math.hypot(ox,oy)
    if k1=='R' or k2=='R':
        R=p1 if k1=='R' else p2; C=p2 if k1=='R' else p1
        ox=max(dx-(R[3])/2,0) if k1=='R' else max(dx-(R[3])/2,0)
        oy=max(dy-(R[4])/2,0)
        r = max(C[3],C[4])/2
        return math.hypot(ox,oy)-r
    # O involved -> bounding circle
    r1=max(p1[3],p1[4])/2 if k1=='O' else p1[3]/2
    r2=max(p2[3],p2[4])/2 if k2=='O' else p2[3]/2
    return math.hypot(dx,dy)-r1-r2

def chip_pads(des,cx,cy):
    return [(cx+o[0],cy+o[1],o[2],o[3],o[4]) for o in rot90_offsets(des)]

def y_ext(des):
    """full half height incl pad"""
    o=rot90_offsets(des)
    return max(abs(p[1])+p[4]/2 for p in o)
def y_c(des):
    """pad-centre half length (for pitch)"""
    o=rot90_offsets(des)
    return max(abs(p[1]) for p in o)
def x_ext(des):
    o=rot90_offsets(des)
    return max(abs(p[0])+p[3]/2 for p in o)
def bbox(pads):
    x0=min(p[0]-p[3]/2 for p in pads); x1=max(p[0]+p[3]/2 for p in pads)
    y0=min(p[1]-p[4]/2 for p in pads); y1=max(p[1]+p[4]/2 for p in pads)
    return x0,x1,y0,y1
