import json,math
live=json.load(open(r".work_conn_20261213/plan/pads_final_layout.json",encoding="utf-8"))
tg=json.load(open(r".work_conn_20261213/plan/cap_template_targets.json",encoding="utf-8"))
GROUPS={'B01':['J20001'],'B02':['J20101'],'B03':['J2020'+str(i) for i in range(1,9)],
'B04':['J204'+str(i).zfill(2) for i in range(1,12)],'B11':['J21001','J21002'],'B12':['J21101','J21102','J21103']}
NEW_ORDER_G=['B03','B12','B01','B11','B02','B04']
new_seq=[]
for g in NEW_ORDER_G: new_seq+=GROUPS[g]
old_seq=sorted([k for k in live if k.startswith('J')],key=lambda k:-live[k]['center']['x'])
print("old seq:",old_seq)
print("new seq:",new_seq)
# keep same x columns (rightmost first): new_seq[0] gets old rightmost x
oldx={c:live[c]['center']['x'] for c in old_seq}
newctr={}
for c,nx in zip(new_seq,[oldx[c] for c in old_seq]): newctr[c]=nx
# verify columns distinct & y same
print("y all same:",len(set(round(live[c]['center']['y'],1) for c in old_seq)))
# new cap targets: template rel to conn center: VLED (dxE, dyV), 5V (dxE, dy5) where dxE depends on east channel center.
# Recompute per new position: east channel = center between conn and its east neighbor (previous in new_seq); leftmost new (rightmost col) uses user strip 12240.
# Template offsets from user: dxv = capx - Jctrx for J20001: 12240-12013.5=226.5 ; dyV=-1151.3 dy5=-1401.3 rel Jctry(-2223.7)
ctry=live['J20001']['center']['y']
DXU=226.5; DYV=-1151.3; DY5=-1401.3
capof={(v['conn'],v['rail']):cap for cap,v in tg.items()}
newtg={}
for i,conn in enumerate(new_seq):
    if i==0: cxE=12240.0
    else: cxE=(newctr[conn]+newctr[new_seq[i-1]])/2
    for rail,dy,rot in (("+VLED",DYV,0),("+5V",DY5,270)):
        cap=capof[(conn,rail)]
        newtg[cap]={"conn":conn,"rail":rail,"cx":round(cxE,1),"cy":round(ctry+dy,1),"rot":rot}
# checks
jp=[]
for ds in new_seq:
    # shift pads by dx
    dx=newctr[ds]-live[ds]['center']['x']
    for p in live[ds]['pads']: jp.append((p['x']+dx,p['y']))
hits=[]
for cap,v in newtg.items():
    for px,py in jp:
        if abs(px-v['cx'])<160.6 and abs(py-v['cy'])<160.6: hits.append((cap,px,py)); break
print("pad hits:",hits[:8],len(hits))
items=list(newtg.items()); close=[]
for i,(ca,va) in enumerate(items):
    for cb,vb in items[i+1:]:
        if abs(va['cx']-vb['cx'])<252 and abs(va['cy']-vb['cy'])<252: close.append((ca,cb))
print("cap-cap bbox overlaps:",close)
edge=[c for c,v in newtg.items() if v['cx']-124<0 or v['cx']+124>12598 or v['cy']-124<-3937 or v['cy']+124>0]
print("edge violations:",edge)
json.dump({"new_seq":new_seq,"newctr":newctr,"newtg":newtg},open(r".work_conn_20261213/plan/new_layout.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
for c in ("C1","C2"): print(c,newtg[c])
