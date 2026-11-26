import sys, math
sys.path.insert(0, 'D:/Document/tempPrj/74Series-CNN/BRD-Cache/B02/analysis')
import arbitrate_geo as ag
from shapely.geometry import Point
from shapely.ops import unary_union

data = ag.load_data(); MIL=0.0254
g15=unary_union([p for p,s,n in data['Inner1']['polys'] if s=='copper'])
g17=unary_union([p for p,s,n in data['Inner3']['polys'] if s=='copper'])

d=__import__('json').load(open('board_before.json',encoding='utf-8'))
VIA_D=24.02; CLR=5.98
pads=[]; lines=[]; vias=[]
for c in d['components']:
    for p in c.get('pads',[]):
        r=max(p.get('width',0),p.get('height',0))/2
        if p.get('hole') and p['hole'][0]: r=max(r,p['hole'][1]/2)
        pads.append((p['x'],p['y'],r,p.get('net','')))
for ln in d['copper']['lines']:
    lines.append((ln['startX'],ln['startY'],ln['endX'],ln['endY'],ln.get('lineWidth',10)/2,ln.get('net','')))
for v in d['copper']['vias']:
    vias.append((v['x'],v['y'],v.get('diameter',24)/2,v.get('net','')))

def segd(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2))
    return math.hypot(px-(x1+t*dx),py-(y1+t*dy))

def margin(x,y,net):
    m=1e9
    for px,py,r,pn in pads:
        if pn in (net,''):continue
        m=min(m,math.hypot(x-px,y-py)-r-VIA_D/2-CLR)
    for x1,y1,x2,y2,hw,ln in lines:
        if ln in (net,''):continue
        m=min(m,segd(x,y,x1,y1,x2,y2)-hw-VIA_D/2-CLR)
    for vx,vy,vr,vn in vias:
        if vn==net:continue
        m=min(m,math.hypot(x-vx,y-vy)-vr-VIA_D/2-CLR)
    return m

# search around U2002 (+5V pad at mil 1520,-950), need copper on both inner +5V layers and clearance
cx,cy=1520.0,-950.0
best=[]
for dx in range(-120,121,5):
    for dy in range(-120,121,5):
        x,y=cx+dx,cy+dy
        mg=margin(x,y,'+5V')
        if mg<=2: continue
        pt=Point(x*MIL,y*MIL)
        d15=g15.distance(pt); d17=g17.distance(pt)
        if d15<=0.305 and d17<=0.305:  # via pad touches both +5V planes
            best.append((math.hypot(dx,dy),-mg,x,y,d15,d17))
best.sort()
print('candidates for U2002 +5V stitch (both Inner1&Inner3 covered):')
for dd,neg,x,y,a,b in best[:12]:
    print(f'  ({x:7.1f},{y:8.1f})mil dist_from_pad={dd:5.1f} clr_margin={-neg:5.1f} d15={a:.3f} d17={b:.3f}')
if not best: print('  NONE found')
