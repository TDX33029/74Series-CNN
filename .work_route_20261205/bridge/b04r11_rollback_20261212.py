#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""回滚B04R-11的未授权改动: 7焊盘网+5V->GND, 删除本次新增的10段+5V连接线, 存盘复核。
目标焊盘: U144 pins 2,4,6,8,11,13 + U161 pin4。用法: python b04r11_rollback_20261212.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARD='B04R_CONV1-11'
TARGETS={('U144','2'),('U144','4'),('U144','6'),('U144','8'),('U144','11'),('U144','13'),('U161','4')}
def ex(win, code, timeout=600):
    rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout)
    d=PF.jl(so) or {}
    return (d.get('result') or {}).get('value')
with eda_lock(timeout=3600, tag='b04r11-rollback'):
    proj,pcb=PF.resolve(BOARD); win=PF.window(); print('win LOCKED',win,BOARD,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base)
    coord={}; padxy={}
    for c in snap0['components']:
        if c['designator'] in ('U144','U161'):
            for p in c.get('pads') or []:
                if (c['designator'],str(p.get('padNumber'))) in TARGETS:
                    assert (p.get('net') or '')=='+5V',(c['designator'],p.get('padNumber'),p.get('net'))
                    key=(int(p.get('layer')),round(float(p['x']),2),round(float(p['y']),2))
                    coord[key]=c['designator']+'.'+str(p.get('padNumber'))
                    padxy[key]=(float(p['x']),float(p['y']))
    assert len(coord)==7,coord
    # find ALL +5V lines added by the unauthorized fix, matched by geometry from the write sols
    sols=json.load(open(r'C:/Users/Lenovo/AppData/Local/Temp/opencode/b04r11_5v_byN.json',encoding='utf-8'))
    want=[]
    for net,sol in sols.items():
        for s in sol['lines']:
            want.append((net,int(s['Layer']),float(s['X1']),float(s['Y1']),float(s['X2']),float(s['Y2'])))
    assert len(want)==10,want
    dellines=[]
    for (net,lay,x1,y1,x2,y2) in want:
        hit=[l for l in snap0['copper']['lines'] if l.get('net')==net and int(l.get('layer'))==lay and
             abs(float(l['startX'])-x1)<0.6 and abs(float(l['startY'])-y1)<0.6 and abs(float(l['endX'])-x2)<0.6 and abs(float(l['endY'])-y2)<0.6 or
             (l.get('net')==net and int(l.get('layer'))==lay and abs(float(l['startX'])-x2)<0.6 and abs(float(l['startY'])-y2)<0.6 and abs(float(l['endX'])-x1)<0.6 and abs(float(l['endY'])-y1)<0.6)]
        assert len(hit)==1,((net,lay,x1,y1,x2,y2),hit)
        dellines.append(hit[0]['primitiveId']); print('added line to delete:',hit[0],flush=True)
    assert len(dellines)==10 and len(set(dellines))==10,dellines
    for pid in dellines:
        val=ex(win,"await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%pid)
        print(' del',pid,val,flush=True); assert val=='ok'
    pads=json.loads(ex(win,"""
    const pads = await eda.pcb_PrimitivePad.getAll();
    return JSON.stringify(pads.map(p=>({id:p.getState_PrimitiveId(), net:p.getState_Net()||'', layer:p.getState_Layer(), x:Math.round(p.getState_X()*100)/100, y:Math.round(p.getState_Y()*100)/100})));
    """))
    changes=[]
    for p in pads:
        key=(int(p['layer']),round(float(p['x']),2),round(float(p['y']),2))
        if key in coord:
            assert p['net']=='+5V',(key,p['net'])
            changes.append(p['id'])
    assert len(changes)==7,changes
    items='['+','.join("{id:'%s',net:'GND'}"%cid for cid in changes)+']'
    r=json.loads(ex(win,"""
    const items = %s; let ok=0; const bad=[];
    for (const it of items) {
      try { const p = await eda.pcb_PrimitivePad.get(it.id); if(!p){bad.push([it.id,'nf']); continue;}
        const a = p.toAsync(); a.setState_Net(it.net); await a.done(); ok++; }
      catch(e){ bad.push([it.id, String(e).slice(0,80)]); }
    }
    return JSON.stringify({ok:ok, bad:bad});
    """ % items, timeout=900))
    print('setState_Net(GND) result:',r,flush=True)
    assert r.get('ok')==7 and not r.get('bad')
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base)
    for c in snap['components']:
        if c['designator'] in ('U144','U161'):
            for p in c.get('pads') or []:
                if (c['designator'],str(p.get('padNumber'))) in TARGETS:
                    print(' verify',c['designator'],p.get('padNumber'),'net=',p.get('net'),flush=True)
                    assert p.get('net')=='GND'
    ids={l['primitiveId'] for l in snap['copper']['lines']}
    assert not (set(dellines) & ids), 'added lines still present'
    ts=time.strftime('%Y%m%d_%H%M%S'); pp=f'.work_route_20261205/dumps_now/{BOARD}.json'
    shutil.copy(pp,pp+f'.bak_rollback_{ts}')
    json.dump(snap,open(pp,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated; lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
print('DONE')
