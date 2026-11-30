import json, sys, os, math
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\reconcile')
import pcb_layout3 as L
AUTH=r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth'
tpl=json.load(open(os.path.join(AUTH,'pad_templates.json'),encoding='utf-8'))
lay=json.load(open(os.path.join(AUTH,'B06A_CONV2_pcb_b2.json'),encoding='utf-8'))
qfp='SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR'
def pads(fp,cx,cy,rot,th=True):
    out=[]
    for n,p in tpl[fp]['pads'].items():
        if p['layer']==12 and not th: continue
        dx,dy=L.rot_pt(p['cx'],p['cy'],rot)
        out.append({'x':cx+dx,'y':cy+dy,'w':p['w'],'h':p['h']})
    return out
# all front TH pads
front=[]
for p in lay['parts']:
    if p['layer']!=1: continue
    for q in pads(p['fp'],p['x'],p['y'],p.get('rot',0),True):
        pass
# only TH
for p in lay['parts']:
    if p['layer']!=1: continue
    for n,q in tpl[p['fp']]['pads'].items():
        if q['layer']!=12: continue
        dx,dy=L.rot_pt(q['cx'],q['cy'],p.get('rot',0))
        front.append({'x':p['x']+dx,'y':p['y']+dy,'w':q['w'],'h':q['h']})
# LED Q211 target
ly=2940
for x in [3534.5+i*0.5 for i in range(30)]:
    my=pads(qfp,x,ly,90,False)
    gap=min(L.pad_gap(a,b) for a in my for b in front)
    # same-layer parts not relevant
    print(x,gap)
