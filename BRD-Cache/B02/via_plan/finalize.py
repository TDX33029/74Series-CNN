import json, math, sys
sys.path.insert(0, 'D:/Document/tempPrj/74Series-CNN/BRD-Cache/B02/analysis')
import arbitrate_geo as ag
from shapely.geometry import Point
from shapely.ops import unary_union
MIL=0.0254

d=json.load(open('board_before.json',encoding='utf-8'))
data=ag.load_data()
GEOM={
 'Inner1':unary_union([p for p,s,n in data['Inner1']['polys'] if s=='copper']),
 'Inner2':unary_union([p for p,s,n in data['Inner2']['polys'] if s=='copper']),
 'Inner3':unary_union([p for p,s,n in data['Inner3']['polys'] if s=='copper']),
 'Inner4':unary_union([p for p,s,n in data['Inner4']['polys'] if s=='copper']),
 'Top':unary_union([p for p,s,n in data['Top']['polys'] if s=='copper']),
 'Bottom':unary_union([p for p,s,n in data['Bottom']['polys'] if s=='copper']),
}
VIA_D=24.02; CLR=5.98
pads=[];lines=[];vias=[]
for c in d['components']:
    for p in c.get('pads',[]):
        r=max(p.get('width',0),p.get('height',0))/2
        if p.get('hole') and p['hole'][0]:r=max(r,p['hole'][1]/2)
        pads.append((p['x'],p['y'],r,p.get('net','')))
for ln in d['copper']['lines']:lines.append((ln['startX'],ln['startY'],ln['endX'],ln['endY'],ln.get('lineWidth',10)/2,ln.get('net','')))
for v in d['copper']['vias']:vias.append((v['x'],v['y'],v.get('diameter',24)/2,v.get('net','')))
def segd(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1;L2=dx*dx+dy*dy
    if L2==0:return math.hypot(px-x1,py-y1)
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

LAYERS={'+5V':['Inner1','Inner3'],'+VLED':['Inner2','Inner4'],'GND':['Top','Bottom']}
# final candidate list (x,y in mil), chosen for: warning mitigation + stitch redundancy
final=[
 ('+VLED','VLED_R2001_dup','R2001 149mil from nearest via; add local via',3321.0,-2940.8),
 ('+VLED','VLED_neck_above','Inner2 y=-38.8 0.213mm neck; stitch above',3311.0,-1577.6),
 ('+VLED','VLED_neck_below','Inner2 y=-38.8 neck; stitch below',3311.0,-1477.6),
 ('+5V','+5V_U2002_stitch','U2002_20 thermal relief redundancy',1555.0,-965.0),
 ('+5V','+5V_mid_stitch','Inner1<->Inner3 mid-board stitch',2000.0,-1990.0),
 ('GND','GND_RP1_1','RP1.1 198mil from nearest GND via',3495.0,-3164.9),
 ('GND','GND_Qcol_top','Q20xx column top GND stitch',3559.4,-431.5),
 ('GND','GND_Qcol_bot','Q20xx column bottom GND stitch',3559.4,-2993.5),
]
print('=== FINAL VIA PLAN validation ===')
rows=[]
for net,name,reason,x,y in final:
    mg=margin(x,y,net)
    pt=Point(x*MIL,y*MIL)
    cov=[]
    for l in LAYERS[net]:
        dmin=GEOM[l].distance(pt)
        cov.append(f'{l}:{"Y" if (GEOM[l].covers(pt) or dmin<=0.305) else "N"}({dmin:.2f})')
    ok = mg>2 and any(('Y' in c) for c in cov)
    rows.append(dict(net=net,name=name,reason=reason,x_mil=x,y_mil=y,
                     x_mm=round(x*MIL,4),y_mm=round(y*MIL,4),clearance_margin_mil=round(mg,2),
                     coverage=' '.join(cov),valid=ok))
    print(f'  {net:<7} {name:<18} ({x:7.1f},{y:8.1f})mil clr={mg:5.1f} {" ".join(cov)} {"OK" if ok else "FAIL"}')

json.dump(rows,open('via_plan_validated.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
print('\nvalidated rows -> via_plan_validated.json')
