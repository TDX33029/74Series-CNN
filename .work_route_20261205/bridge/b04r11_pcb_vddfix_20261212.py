#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-11 PCB修复(用户授权): 23个VDD焊盘 + U144/U161的7个信号绑高焊盘 网GND->+5V, 与已修原理图一致。
用法: python b04r11_pcb_vddfix_20261212.py"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARD='B04R_CONV1-11'
VDD={'U79':'14','U125':'16','U126':'16','U127':'16','U128':'16','U129':'20','U142':'16','U143':'16','U144':'20','U145':'16','U146':'16','U147':'16','U148':'16','U152':'16','U153':'16','U154':'16','U155':'16','U156':'16','U157':'16','U158':'16','U159':'16','U160':'20','U161':'20'}
SIG={'U144':['2','4','6','8','11','13'],'U161':['4']}
TARGETS={(d,p) for d,p in VDD.items()} | {(d,p) for d,ps in SIG.items() for p in ps}
assert len(TARGETS)==30
def ex(win, code, timeout=900):
    rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout+300)
    return (PF.jl(so) or {}).get('result',{}).get('value')
with eda_lock(timeout=3600, tag='b04r11-pcb-vddfix'):
    proj,pcb=PF.resolve(BOARD); win=PF.window(); print('win LOCKED',win,BOARD,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base)
    coord={}
    for c in snap0['components']:
        for p in c.get('pads') or []:
            if (c['designator'],str(p.get('padNumber'))) in TARGETS:
                assert (p.get('net') or '')=='GND',(c['designator'],p.get('padNumber'),p.get('net'))
                coord[(int(p.get('layer')),round(float(p['x']),2),round(float(p['y']),2))]=c['designator']+'.'+str(p.get('padNumber'))
    assert len(coord)==30,len(coord)
    pads=json.loads(ex(win,"""
    const pads = await eda.pcb_PrimitivePad.getAll();
    return JSON.stringify(pads.map(p=>({id:p.getState_PrimitiveId(), net:p.getState_Net()||'', layer:p.getState_Layer(), x:Math.round(p.getState_X()*100)/100, y:Math.round(p.getState_Y()*100)/100})));
    """))
    changes=[]
    for p in pads:
        key=(int(p['layer']),round(float(p['x']),2),round(float(p['y']),2))
        if key in coord:
            assert p['net']=='GND',(key,p['net'])
            changes.append(p['id'])
    assert len(changes)==30,len(changes)
    print('pads to change:',len(changes),flush=True)
    items='['+','.join("{id:'%s',net:'+5V'}"%cid for cid in changes)+']'
    r=json.loads(ex(win,"""
    const items = %s; let ok=0; const bad=[];
    for (const it of items) {
      try { const p = await eda.pcb_PrimitivePad.get(it.id); if(!p){bad.push([it.id,'nf']); continue;}
        const a = p.toAsync(); a.setState_Net(it.net); await a.done(); ok++; }
      catch(e){ bad.push([it.id, String(e).slice(0,80)]); }
    }
    return JSON.stringify({ok:ok, bad:bad});
    """ % items, timeout=900))
    print('setState_Net result:',r,flush=True)
    assert r.get('ok')==30 and not r.get('bad')
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base)
    n_ok=0
    for c in snap['components']:
        for p in c.get('pads') or []:
            if (c['designator'],str(p.get('padNumber'))) in TARGETS:
                assert p.get('net')=='+5V',(c['designator'],p.get('padNumber'),p.get('net'))
                n_ok+=1
    assert n_ok==30,n_ok
    print('verify: 30/30 pads now +5V',flush=True)
    ts=time.strftime('%Y%m%d_%H%M%S'); pp=f'.work_route_20261205/dumps_now/{BOARD}.json'
    shutil.copy(pp,pp+f'.bak_vddfix_{ts}')
    json.dump(snap,open(pp,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated',flush=True)
print('DONE')
