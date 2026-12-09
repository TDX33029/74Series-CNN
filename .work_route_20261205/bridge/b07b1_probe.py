#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1探针（持edalock只读）：原生DRC基线 + 4个+VLED孤立孔周边同网线/填充/焊盘定性。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
import fills as FIL
board='B07A_POOL2_b1'
out={'board':board}
HOLES={'1b290740d14a6251':(848.67,571.0),'2d75c579dfebad33':(872.0,316.0),
       '73446c21a8f86193':(520.0,800.0),'151abf204dda81ed':(800.0,740.0)}
def counts(d1):
    r=d1.get('result') if isinstance(d1,dict) else None
    return (r.get('counts') if isinstance(r,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b07b1-probe'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    out['open_rc']=rc; out['ready']=PF.ready(base,pcb,proj,win)
    d0=PF.drc_run(base)
    out['counts']=counts(d0)
    out['conn']=PF.conn_nets(d0)
    vs=(d0.get('violations') or []) if isinstance(d0,dict) else []
    out['violations']=[{k:v.get(k) for k in ('rule','objType','net','layer','objs','message')} for v in vs]
    snap=PF.snapshot(base)
    json.dump(snap,open('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json','w',encoding='utf-8'),ensure_ascii=False)
    out['nlines']=len(snap['copper']['lines']); out['nvias']=len(snap['copper']['vias'])
    fills=FIL.load('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json') if False else None
    # FIL.load 读路径：与dump同格式? 这里用snap saved 文件再试(失败则记录)
    try:
        import fills as F2
        fl=F2.load('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json')
        out['nfill_entries']=len(fl)
    except Exception as e:
        out['fill_load_err']=repr(e); fl=[]
    def inF(net,lay,x,y):
        if not fl: return []
        return [i for i,(n,l,r,bb) in enumerate(fl) if n==net and l==lay and F2.inside([(n,l,r,bb)],n,l,x,y)]
    lines=snap['copper']['lines']; vias=snap['copper']['vias']
    for pref,(hx,hy) in HOLES.items():
        near=[{'pid':str(l.get('primitiveId') or '')[:16],'net':l.get('net'),'layer':l.get('layer'),
               'a':(round(float(l['startX']),1),round(float(l['startY']),1)),
               'b':(round(float(l['endX']),1),round(float(l['endY']),1)),
               'dmin':round(min(math.hypot(float(p[0])-hx,float(p[1])-hy) for p in [(l['startX'],l['startY']),(l['endX'],l['endY'])] +
                                  [(float(l['startX'])+t*(float(l['endX'])-float(l['startX'])),float(l['startY'])+t*(float(l['endY'])-float(l['startY']))) for t in (0.25,0.5,0.75)]),1)}
              for l in lines if (l.get('net') or '')=='+VLED']
        near.sort(key=lambda z:z['dmin'])
        pads=[]
        for c in snap['components']:
            for p in c.get('pads') or []:
                dd=math.hypot(float(p['x'])-hx,float(p['y'])-hy)
                if dd<260: pads.append((round(dd,1),c.get('designator'),p.get('pin'),p.get('net'),p.get('layer'),(round(float(p['x']),1),round(float(p['y']),1))))
        pads.sort()
        out.setdefault('holes',{})[pref[:8]]={'xy':(hx,hy),'lines_near':near[:4],'pads_near':pads[:5],
            'fill18':inF('+VLED',18,hx,hy)}
        print(pref[:8],(hx,hy),'fill18=',inF('+VLED',18,hx,hy),'lines=',[(z['pid'][:8],z['layer'],z['a'],z['b'],z['dmin']) for z in near[:3]],'pads=',pads[:3])
json.dump(out,open('.work_route_20261205/bridge/B07b1_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('counts',out['counts'],'conn',out['conn'])
for v in out['violations']: print(v['rule'],v['net'],v['objType'],v['objs'],v['message'][:120])
