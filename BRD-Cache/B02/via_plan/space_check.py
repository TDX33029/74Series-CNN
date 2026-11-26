import json, math

d = json.load(open('board_before.json', encoding='utf-8'))
VIA_D = 24.02   # mil outer diameter
CLR = 5.98      # mil clearance
NEED = VIA_D/2 + CLR  # min center distance from other-net copper ~18mil

# gather all copper obstacles: pads (with net), lines (with net), vias
pads=[]
for c in d['components']:
    for p in c.get('pads',[]):
        # effective radius from width/height
        r = max(p.get('width',0), p.get('height',0))/2
        if p.get('hole') and p['hole'][0]:
            r = max(r, p['hole'][1]/2)
        pads.append((p['x'],p['y'],r,p.get('net',''),c['designator']+'.'+p.get('padNumber','?')))
lines=[]
for ln in d['copper']['lines']:
    lines.append((ln['startX'],ln['startY'],ln['endX'],ln['endY'],ln.get('lineWidth',10)/2,ln.get('net','')))
vias=[(v['x'],v['y'],v.get('diameter',24)/2,v.get('net','')) for v in d['copper']['vias']]

def seg_dist(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1
    L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2))
    return math.hypot(px-(x1+t*dx), py-(y1+t*dy))

def check(name,net,x,y,verbose=True):
    """return list of conflicts (other-net too close)"""
    conflicts=[]
    # pads
    for px,py,r,pnet,pref in pads:
        if pnet==net or pnet=='': continue
        dd=math.hypot(x-px,y-py)
        if dd < r + VIA_D/2 + CLR:
            conflicts.append(('pad',pref,pnet,round(dd,1),round(r,1)))
    # lines
    for x1,y1,x2,y2,hw,lnet in lines:
        if lnet==net or lnet=='': continue
        dd=seg_dist(x,y,x1,y1,x2,y2)
        if dd < hw + VIA_D/2 + CLR:
            conflicts.append(('line',lnet,round(dd,1),round(hw,1)))
    # vias
    for vx,vy,vr,vnet in vias:
        if vnet==net: continue
        dd=math.hypot(x-vx,y-vy)
        if dd < vr + VIA_D/2 + CLR:
            conflicts.append(('via',vnet,round(dd,1)))
    return conflicts

# candidate positions from warning targets + stitch points
cands = [
    # +VLED: duplicate via near R2001 (149mil from existing) -> place close to pad
    ('+VLED','R2001_near', 3311.0, -2900.0),
    ('+VLED','R2001_dup',  3335.0, -2920.8),
    # +VLED Inner2 neck at mm(84.1,-38.8) -> mil
    ('+VLED','neck_y-38.8', round(84.1/0.0254,1), round(-38.8/0.0254,1)),
    # +5V stitch near U2002 (mm 38.608,-24.130)
    ('+5V','U2002_stitch', round(38.608/0.0254,1), round(-24.130/0.0254,1)),
    # +5V mid-board stitch far from RP1 via
    ('+5V','U2002_20_dup', 1520.0, -1000.0),
    # GND near RP1.1 (198mil) and Q right column right side
    ('GND','RP1_1_near', 3480.0, -3200.0),
    ('GND','Q_col_stitch', 3600.0, -2900.0),
]

for net,name,x,y in cands:
    cf=check(name,net,x,y)
    status='OK' if not cf else f'CONFLICT({len(cf)})'
    print(f'{net:<7} {name:<16} ({x:8.1f},{y:9.1f}) {status}')
    if cf:
        for c in cf[:6]: print('      ',c)
