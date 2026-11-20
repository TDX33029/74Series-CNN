import json, math

KIND = {
 'U7081':'p28','U7082':'p28','U7083':'p28','U7084':'p28',
 'U7065':'p20o','U7066':'p20o','U7071':'p20o','U7072':'p20o',
 'U7112':'p20c',
 'U7068':'p16a','U7069':'p16a','U7070':'p16a','U7073':'p16a','U7074':'p16a',
 'U7075':'p16a','U7076':'p16a','U7098':'p16a','U7099':'p16a',
 'U7089':'p16b','U7090':'p16b','U7093':'p16b','U7094':'p16b','U7103':'p16b','U7104':'p16b',
}
# kind: hx(long cross half), halfLen(along rows), core half x/y, radius
GEO = {
 'p28':  (307.1, 650, 0.0, 0.0, 35.45),
 'p20o': (156.3, 450, 7.15, 0.0, 28.8),
 'p20c': (150.0, 450, 0.0, 0.0, 35.45),
 'p16a': (144.9, 350, 0.0, 0.0, 31.5),
 'p16b': (150.0, 350, 0.0, 0.0, 31.5),
}
NROW = {'p28':14,'p20o':10,'p20c':10,'p16a':8,'p16b':8}

def pads_rot90(des,x,y):
    """pads at x+-hx, y=-hl..+hl step100 ; pin1 RECT at (+hx,-hl)"""
    k=KIND[des]; hx,hl,chx,chy,r=GEO[k]; n=NROW[k]
    out=[]
    for i in range(n):
        yy=y-hl+i*100
        out.append((x-hx, yy, chx, chy, r))
        if i==0: out.append((x+hx, yy, r, r, 0.0))     # RECT pin1
        else:    out.append((x+hx, yy, chx, chy, r))
    return out

def pads_rot0(des,x,y):
    """rot0: pads at x=-hl..+hl step100, y+-hx; pin1 RECT at (-hl,-hx)"""
    k=KIND[des]; hx,hl,chx,chy,r=GEO[k]; n=NROW[k]
    out=[]
    for i in range(n):
        xx=x-hl+i*100
        out.append((xx, y-hx, chx, chy, r))
        if i==0: out.append((xx, y+hx, r, r, 0.0))
        else:    out.append((xx, y+hx, chx, chy, r))
    return out

def dist(a,b):
    dx=max(abs(a[0]-b[0])-(a[2]+b[2]),0.0)
    dy=max(abs(a[1]-b[1])-(a[3]+b[3]),0.0)
    return math.hypot(dx,dy)-a[4]-b[4]

BOARD_X1=3937.0079; BOARD_Y0=0.0; BOARD_Y1=-3228.3465
HDR=[]
for i in range(32):
    yy=-70-i*100
    for xx in (45,145):
        HDR.append((xx,yy,31.5,31.5,0.0) if (i==31 and xx==145) else (xx,yy,0,0,31.5))

def evaluate(place, verbose=True):
    """place: list of (des, x, y, rot)"""
    allp=[]
    for des,x,y,rot in place:
        for p in (pads_rot90(des,x,y) if rot==90 else pads_rot0(des,x,y)):
            allp.append((des,p))
    by={}
    for des,p in allp: by.setdefault(des,[]).append(p)
    ks=list(by); worst=[]
    for i in range(len(ks)):
        for j in range(i+1,len(ks)):
            m=1e9; wp=None
            for a in by[ks[i]]:
                for b in by[ks[j]]:
                    d=dist(a,b)
                    if d<m: m=d; wp=(a,b)
            worst.append((m,ks[i],ks[j],wp))
    worst.sort()
    hw=sorted((min(dist(p,h) for p in by[d] for h in HDR), d) for d in ks)
    ew=sorted((min(p[0]-p[2]-p[4], BOARD_X1-(p[0]+p[2]+p[4]),
                   BOARD_Y0-(p[1]+p[3]+p[4]), (p[1]-p[3]-p[4])-BOARD_Y1), d)
              for d,p in allp)
    # board edge must be min over pads, not per pad min of 4 (ok as computed per pad then min)
    if verbose:
        print('worst chip-chip:')
        for m,a,b,wp in worst[:10]:
            print('   %7.2f %s-%s  %s %s'%(m,a,b,tuple(round(v,1) for v in wp[0][:2]),tuple(round(v,1) for v in wp[1][:2])))
        print('chip-header:', [(round(m,1),d) for m,d in hw[:3]])
        print('chip-edge:', [(round(m,1),d) for m,d in ew[:3]])
    return worst, hw, ew

if __name__=='__main__':
    plan = [
      [('U7065',381.3,-50,90),('U7066',381.3,-1030,90),('U7112',381.3,-2010,90)],
      [('U7081',914.7,-100,90),('U7082',914.7,-1480,90)],
      [('U7071',1448.1,-50,90),('U7072',1448.1,-1030,90)],
      [('U7083',1981.5,-100,90),('U7084',1981.5,-1480,90)],
      [('U7103',2508.6,-50,90),('U7104',2508.6,-830,90),('U7089',2508.6,-1610,90),('U7090',2508.6,-2390,90)],
      [('U7093',2878.6,-100,90),('U7094',2878.6,-880,90),('U7098',2878.6,-1660,90),('U7099',2878.6,-2440,90)],
      [('U7068',3248.6,-50,90),('U7074',3248.6,-830,90),('U7069',3248.6,-1610,90),('U7075',3248.6,-2390,90)],
      # band (rot=0)
      [('U7070',986.5,-2650,0)],
      [('U7076',1766.5,-2650,0)],
      [('U7073',986.5,-3020,0)],
    ]
    flat=[p for c in plan for p in c]
    w,h,e=evaluate(flat)
    print('MIN chip-chip %.2f' % w[0][0])
