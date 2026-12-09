#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r7 落盘核查（一次性，持edalock，只读）：开工程->ready->snapshot，
比对 r7 plan 9段2孔是否在板，输出缺失几何集到 B01_SUPERVISOR_r7_missing.json。不写不删。"""
import json, os, sys, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B01_SUPERVISOR'
plan=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_r5added.json',encoding='utf-8'))
rec={'board':board}
with eda_lock(timeout=7200,tag='b01-r7-probe'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    log('ready n=%s'%n)
    snap=PF.snapshot(base)
    rec['win']=win; rec['ncomp']=len(snap.get('components') or [])
    rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
    def key_l2(net,lay,x1,y1,x2,y2): return (net,int(lay),round(float(x1),2),round(float(y1),2),round(float(x2),2),round(float(y2),2))
    line_by_key={}
    for l in snap['copper']['lines']:
        line_by_key.setdefault(key_l2(l.get('net'),l['layer'],l['startX'],l['startY'],l['endX'],l['endY']),[]).append(str(l['primitiveId']))
        line_by_key.setdefault(key_l2(l.get('net'),l['layer'],l['endX'],l['endY'],l['startX'],l['startY']),[]).append(str(l['primitiveId']))
    via_by_key={}
    for v in snap['copper']['vias']:
        via_by_key.setdefault((v.get('net'),round(float(v['x']),2),round(float(v['y']),2)),[]).append(str(v['primitiveId']))
    missing_segs=[]; present_segs=[]
    for s in plan['segs']:
        ids=line_by_key.get(key_l2(s[0],s[1],s[2],s[3],s[4],s[5]),[])
        (present_segs if ids else missing_segs).append({'seg':s,'ids':ids[:2]})
    missing_vias=[]; present_vias=[]
    for v in plan['vias']:
        ids=via_by_key.get((v[0],round(float(v[1]),2),round(float(v[2]),2)),[])
        (present_vias if ids else missing_vias).append({'via':v,'ids':ids[:2]})
    rec['present_segs']=present_segs; rec['missing_segs']=[m['seg'] for m in missing_segs]
    rec['present_vias']=present_vias; rec['missing_vias']=[m['via'] for m in missing_vias]
    log('present segs=%d missing segs=%d | present vias=%d missing vias=%d'%(len(present_segs),len(missing_segs),len(present_vias),len(missing_vias)))
    for m in missing_segs: log(' MISSING SEG %s'%m)
    for m in missing_vias: log(' MISSING VIA %s'%m)
    for p in present_segs: log(' PRESENT SEG %s id=%s'%(p['seg'],p['ids'][0][:8] if p['ids'] else '-'))
    json.dump(snap,open('.work_route_20261205/bridge/%s_snap_r7probe.json'%board,'w',encoding='utf-8'),ensure_ascii=False)
    d1=PF.drc_run(base)
    res=d1.get('result') if isinstance(d1,dict) else None
    counts=(res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
    rec['drc_counts']=counts; rec['drc_passed']=d1.get('passed') if isinstance(d1,dict) else None
    rec['conn_nets']=PF.conn_nets(d1)
    if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
    log('DRC counts=%s passed=%s'%(counts,rec['drc_passed']))
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r7_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE counts=',rec.get('drc_counts'),'missing_segs=',len(rec.get('missing_segs') or []),'missing_vias=',len(rec.get('missing_vias') or []))
