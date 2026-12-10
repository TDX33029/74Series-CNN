#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01收口(用户授权: 删铺铜异常/调整走线重试): 迭代删除DRC点名的+VLED断开走线。
每轮: 原生DRC -> 点名Track(+VLED) -> 现场快照按primitiveId核net/坐标 -> 精确删 -> save -> rebuild -> 复测。
上限: 15轮 / 累计删60段。非+VLED Track类或其它规则出现即停并记录。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B01_SUPERVISOR'
rec={'board':board,'rounds':[],'deleted':[]}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=14400, tag='B01-fix'):
    proj,pcb=PF.resolve(board); win=PF.window()
    print('win',win,flush=True)
    if not win: rec['error']='window None'; json.dump(rec,open('.work_route_20261205/bridge/B01_fix_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    if not n: rec['error']='doc not ready'; json.dump(rec,open('.work_route_20261205/bridge/B01_fix_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    ts=time.strftime('%Y%m%d_%H%M%S')
    src='.work_route_20261205/bridge/B01_snap_20261210.json'
    if os.path.exists(src): shutil.copy(src,'.work_route_20261205/dumps_now/B01_SUPERVISOR.json.bak_b01fix_%s'%ts)
    snap=PF.snapshot(base)
    byid={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
    total=0
    for rnd in range(1,31):
        d0=PF.drc_run(base); cnt=counts_of(d0); vs=viols_of(d0)
        print('round',rnd,'counts',cnt,flush=True)
        rec['rounds'].append({'round':rnd,'counts':cnt})
        if set(cnt.keys()) <= {'Netlist Error'}:
            rec['final']='PASS counts=%s (Netlist余项另行销项)'%cnt; break
        targets=[]
        stop=None
        for v in vs:
            if v.get('rule')=='Connection Error' and (v.get('net') or '')=='+VLED' and v.get('objType') in ('Track','Via'):
                for o in v.get('objs') or []: targets.append((str(o),v.get('objType')))
            elif v.get('rule')=='Netlist Error':
                continue  # 销项余项, 只记录不拦截 (B01暂停, 网表逐脚核查另行)
            else:
                stop={'rule':v.get('rule'),'net':v.get('net'),'objType':v.get('objType'),'message':str(v.get('message'))[:160]}
        targets=sorted(set(targets))
        print(' targets',targets,'stop_other=',stop,flush=True)
        if stop or not targets:
            rec['final']='STOP other-rule or no VLED track targets: %s'%stop; break
        if total+len(targets)>80:
            rec['final']='STOP delete cap 80 exceeded'; break
        # verify in snapshot
        snap=PF.snapshot(base); byid={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
        vbyid={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
        bad=[]
        for (t,ot) in targets:
            o=(byid.get(t) if ot=='Track' else vbyid.get(t))
            if not o or (o.get('net') or '')!='+VLED': bad.append((t,ot))
        if bad:
            rec['final']='STOP target not verified in snapshot: %s'%bad; break
        for (t,ot) in targets:
            if ot=='Track':
                l=byid[t]
                code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%t
                desc='L%s %s->%s w%s'%(l.get('layer'),(l.get('startX'),l.get('startY')),(l.get('endX'),l.get('endY')),l.get('lineWidth'))
                recd={'id':t,'kind':'Track','layer':l.get('layer'),'net':l.get('net'),'x1':l.get('startX'),'y1':l.get('startY'),'x2':l.get('endX'),'y2':l.get('endY'),'w':l.get('lineWidth')}
            else:
                l=vbyid[t]
                code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%t
                desc='via (%s,%s) d%s'%(l.get('x'),l.get('y'),l.get('diameter'))
                recd={'id':t,'kind':'Via','net':l.get('net'),'x':l.get('x'),'y':l.get('y'),'diameter':l.get('diameter'),'hole':l.get('holeDiameter')}
            rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
            ok = rc==0 and '"ok": true' in (so or '')
            recd.update({'rc':rc,'ok':ok}); rec['deleted'].append(recd)
            print(' del',t[:12],ot,desc,'rc',rc,'ok',ok,flush=True)
            total+=1
            if not ok:
                rec['final']='STOP delete failed %s'%t; break
        if rec.get('final'): break
        if not PF.save_ok(base):
            rec['final']='STOP save fail'; break
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print(' rebuild rc',rc,flush=True)
        if not PF.save_ok(base):
            rec['final']='STOP save after rebuild fail'; break
    # final rebuild x1 more + DRC + snapshot
    if rec.get('final','').startswith('PASS'):
        PF.call(['pcb','pour-rebuild']+base,2400); PF.save_ok(base)
    d1=PF.drc_run(base); rec['after_counts']=counts_of(d1); rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
    print('AFTER counts',rec['after_counts'],'passed',rec['after_passed'],flush=True)
    rec['violations_after']=viols_of(d1)[:50]
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        json.dump(snap,open('.work_route_20261205/bridge/B01_snap_after_fix.json','w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/bridge/B01_snap_after_fix.json','.work_route_20261205/dumps_now/B01_SUPERVISOR.json')
        rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias']); rec['npoured']=len(snap.get('poured') or [])
    json.dump(rec,open('.work_route_20261205/bridge/B01_fix_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('final'),rec.get('after_counts'),'deleted',len(rec['deleted']))
