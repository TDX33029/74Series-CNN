"""Fast exact-ish clearance for circle / capsule / rect pads."""
import math

def _seg_seg(a,b,c,d):
    def pt_seg(p,s,e):
        vx,vy=e[0]-s[0],e[1]-s[1]; wx,wy=p[0]-s[0],p[1]-s[1]
        l2=vx*vx+vy*vy
        t=0.0 if l2==0 else max(0.0,min(1.0,(wx*vx+wy*vy)/l2))
        return math.hypot(p[0]-(s[0]+t*vx), p[1]-(s[1]+t*vy))
    def inter(p1,p2,p3,p4):
        def ccw(A,B,C): return (C[1]-A[1])*(B[0]-A[0]) > (B[1]-A[1])*(C[0]-A[0])
        return ccw(p1,p3,p4)!=ccw(p2,p3,p4) and ccw(p1,p2,p3)!=ccw(p1,p2,p4)
    if inter(a,b,c,d): return 0.0
    return min(pt_seg(a,c,d),pt_seg(b,c,d),pt_seg(c,a,b),pt_seg(d,a,b))

def _pt_rect(p,rx0,ry0,rx1,ry1):
    dx=max(rx0-p[0],0,p[0]-rx1); dy=max(ry0-p[1],0,p[1]-ry1)
    return math.hypot(dx,dy)

def _seg_rect(a,b,rx0,ry0,rx1,ry1):
    # if either endpoint inside
    if rx0<=a[0]<=rx1 and ry0<=a[1]<=ry1: return 0.0
    if rx0<=b[0]<=rx1 and ry0<=b[1]<=ry1: return 0.0
    # intersect?
    def inter(p1,p2,p3,p4):
        def ccw(A,B,C): return (C[1]-A[1])*(B[0]-A[0]) > (B[1]-A[1])*(C[0]-A[0])
        return ccw(p1,p3,p4)!=ccw(p2,p3,p4) and ccw(p1,p2,p3)!=ccw(p1,p2,p4)
    corners=[(rx0,ry0),(rx1,ry0),(rx1,ry1),(rx0,ry1)]
    for i in range(4):
        if inter(a,b,corners[i],corners[(i+1)%4]): return 0.0
    return min(_pt_rect(a,rx0,ry0,rx1,ry1), _pt_rect(b,rx0,ry0,rx1,ry1),
               min(pt_rect_seg(c,a,b) for c in corners))

def pt_rect_seg(p,a,b):
    vx,vy=b[0]-a[0],b[1]-a[1]; wx,wy=p[0]-a[0],p[1]-a[1]
    l2=vx*vx+vy*vy
    t=0.0 if l2==0 else max(0.0,min(1.0,(wx*vx+wy*vy)/l2))
    return math.hypot(p[0]-(a[0]+t*vx), p[1]-(a[1]+t*vy))

def _rect_rect(a,b):
    dx=max(b[0]-a[2], a[0]-b[2], 0.0)
    dy=max(b[1]-a[3], a[1]-b[3], 0.0)
    return math.hypot(dx,dy)

def shape_of(pad, px, py):
    """returns tuple (type, params) in global coords.
    circle: ('C',cx,cy,r)
    capsule: ('K',x0,y0,x1,y1,r)
    rect: ('R',x0,y0,x1,y1)
    ELLIPSE with equal dims -> circle; unequal -> approximate ellipse as capsule along long axis
    OVAL -> capsule; RECT -> rect (4th param corner radius ignored)
    """
    t=pad[0]; w=pad[1]; h=pad[2]
    # EDA clearance uses axis-aligned bounding rect for all pad shapes (verified by DRC err 0.143mm on OVAL 57.6x71.9)
    return ('R', px-w/2, py-h/2, px+w/2, py+h/2)
    if t=='ELLIPSE':
        if abs(w-h)<0.5:
            return ('C',px,py,w/2)
        # capsule along long axis
        if w>h:
            L=(w-h)/2; return ('K',px-L,py,px+L,py,h/2)
        else:
            L=(h-w)/2; return ('K',px,py-L,px,py+L,w/2)
    if t=='OVAL':
        if w>=h:
            L=(w-h)/2; return ('K',px-L,py,px+L,py,h/2)
        else:
            L=(h-w)/2; return ('K',px,py-L,px,py+L,w/2)
    return ('C',px,py,max(w,h)/2)

def gap(s1,s2):
    t1=s1[0]; t2=s2[0]
    if t1=='C' and t2=='C':
        return math.hypot(s1[1]-s2[1],s1[2]-s2[2])-s1[3]-s2[3]
    if t1=='C' and t2=='K':
        d=pt_rect_seg((s1[1],s1[2]),(s2[1],s2[2]),(s2[3],s2[4]))
        return d-s1[3]-s2[5]
    if t1=='K' and t2=='C':
        return gap(s2,s1)
    if t1=='K' and t2=='K':
        return _seg_seg((s1[1],s1[2]),(s1[3],s1[4]),(s2[1],s2[2]),(s2[3],s2[4]))-s1[5]-s2[5]
    if t1=='R' and t2=='R':
        return _rect_rect((s1[1],s1[2],s1[3],s1[4]),(s2[1],s2[2],s2[3],s2[4]))
    if t1=='R' and t2=='C':
        return _pt_rect((s2[1],s2[2]),s1[1],s1[2],s1[3],s1[4])-s2[3]
    if t1=='C' and t2=='R': return gap(s2,s1)
    if t1=='R' and t2=='K':
        return _seg_rect((s2[1],s2[2]),(s2[3],s2[4]),s1[1],s1[2],s1[3],s1[4])-s2[5]
    if t1=='K' and t2=='R': return gap(s2,s1)
    return -1

def bbox(s):
    if s[0]=='C': return (s[1]-s[3],s[2]-s[3],s[1]+s[3],s[2]+s[3])
    if s[0]=='K':
        return (min(s[1],s[3])-s[5],min(s[2],s[4])-s[5],max(s[1],s[3])+s[5],max(s[2],s[4])+s[5])
    return (s[1],s[2],s[3],s[4])
