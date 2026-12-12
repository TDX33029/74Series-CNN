#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-11修复: U144 pins 2,4,6,8,11,13 + U161 pin4 的PCB焊盘网由GND改为+5V(与原理图/仿真基线一致)。
仿真基线 merged_fresh20261211_final.json 已确认这些脚=+5V(SN74HC688 Q输入阈值常量), PCB侧为旧版导入残留。
用法: EDA_WINDOW=<id> python b04r11_padnet_fix_20261212.py"""
import json, os, sys, time, shutil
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
with eda_lock(timeout=3600, tag='b04r11-padnet'):
    proj,pcb=PF.resolve(BOARD); win=PF.window(); print('win LOCKED',win,BOARD,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base)
    coord={}
    for c in snap0['components']:
        if c['designator'] in ('U144','U161'):
            for p in c.get('pads') or []:
                if (c['designator'],str(p.get('padNumber'))) in TARGETS:
                    assert (p.get('net') or '')=='GND',(c['designator'],p.get('padNumber'),p.get('net'))
                    coord[(int(p.get('layer')),round(float(p['x']),2),round(float(p['y']),2))]=c['designator']+'.'+str(p.get('padNumber'))
    assert len(coord)==7,coord
    print('targets:',coord,flush=True)
    pads=json.loads(ex(win,"""
    const pads = await eda.pcb_PrimitivePad.getAll();
    return JSON.stringify(pads.map(p=>({id:p.getState_PrimitiveId(), net:p.getState_Net()||'', layer:p.getState_Layer(), x:Math.round(p.getState_X()*100)/100, y:Math.round(p.getState_Y()*100)/100})));
    """))
    changes=[]
    for p in pads:
        key=(int(p['layer']),round(float(p['x']),2),round(float(p['y']),2))
        if key in coord:
            assert p['net']=='GND',(key,p['net'])
            changes.append((p['id'],coord[key]))
    assert len(changes)==7,changes
    print('found pads to change:',changes,flush=True)
    items='['+','.join("{id:'%s',net:'+5V'}"%cid for cid,_ in changes)+']'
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
    assert r.get('ok')==7 and not r.get('bad')
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base)
    for c in snap['components']:
        if c['designator'] in ('U144','U161'):
            for p in c.get('pads') or []:
                if (c['designator'],str(p.get('padNumber'))) in TARGETS:
                    print(' verify',c['designator'],p.get('padNumber'),'net=',p.get('net'),flush=True)
                    assert p.get('net')=='+5V'
    ts=time.strftime('%Y%m%d_%H%M%S'); pp=f'.work_route_20261205/dumps_now/{BOARD}.json'
    shutil.copy(pp,pp+f'.bak_padnetfix_{ts}')
    json.dump(snap,open(pp,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated',flush=True)
print('DONE')
