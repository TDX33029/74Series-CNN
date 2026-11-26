import json, math

d = json.load(open('board_before.json', encoding='utf-8'))
VIA_D = 24.02
CLR = 5.98

pads=[]
for c in d['components']:
    for p in c.get('pads',[]):
        r = max(p.get('width',0), p.get('height',0))/2
        if p.get('hole') and p['hole'][0]:
            r = max(r, p['hole'][1]/2)
        pads.append((p['x'],p['y'],r,p.get('net',''),c['designator']+'.'+p.get('padNumber','?')))
lines=[]
for ln in d['copper']['lines']:
    lines.append((ln['startX'],ln['startY'],ln['endX'],ln['endY'],ln.get('lineWidth',10)/2,ln.get('net','')))
vias=[(v['x'],v['y'],v.get('diameter',24)/2,v.get('net','')) for v in d['copper']['vias']]

def seg_dist(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2))
    return math.hypot(px-(x1+t*dx), py-(y1+t*dy))

def clearance(x,y,net):
    """min clearance margin; >0 means legal. Ignore same-net copper/vias."""
    margin=1e9
    for px,py,r,pnet,_ in pads:
        if pnet in (net,''): continue
        margin=min(margin, math.hypot(x-px,y-py) - r - VIA_D/2 - CLR)
    for x1,y1,x2,y2,hw,lnet in lines:
        if lnet in (net,''): continue
        margin=min(margin, seg_dist(x,y,x1,y1,x2,y2) - hw - VIA_D/2 - CLR)
    for vx,vy,vr,vnet in vias:
        if vnet==net: continue
        margin=min(margin, math.hypot(x-vx,y-vy) - vr - VIA_D/2 - CLR)
    return margin

def search(net, cx, cy, rx, ry, step=10, want=3):
    best=[]
    x0,x1=cx-rx,cx+rx; y0,y1=cy-ry,cy+ry
    nx=int((x1-x0)/step)+1; ny=int((y1-y0)/step)+1
    for i in range(nx):
        for j in range(ny):
            x=x0+i*step; y=y0+j*step
            m=clearance(x,y,net)
            if m>0:
                dd=math.hypot(x-cx,y-cy)
                best.append((dd,m,round(x,1),round(y,1)))
    best.sort(key=lambda z:(z[0]))  # closest to target
    return best[:want]

targets = [
    ('+VLED','R2001_pad',3311.0,-2920.8, 60,60),
    ('+VLED','neck_38.8mm',3311.0,-1527.6, 80,80),
    ('+5V','U2002_stitch',1520.0,-950.0, 60,60),
    ('+5V','mid_stitch',2000.0,-2000.0, 400,400),
    ('GND','RP1_1_near',3505.0,-3164.9, 60,60),
    ('GND','Qcol_top',3559.4,-441.5, 60,60),
    ('GND','Qcol_bot',3559.4,-3003.5, 60,60),
]
for net,name,cx,cy,rx,ry in targets:
    res=search(net,cx,cy,rx,ry,step=10,want=4)
    print(f'\n{net} {name} target({cx},{cy}):')
    if not res:
        print('   NO VALID POINT in window')
    for dd,m,x,y in res:
        print(f'   ({x:8.1f},{y:9.1f}) dist={dd:6.1f}mil margin={m:5.1f}mil')
