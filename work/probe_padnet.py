#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小实验：确认 pcb_PrimitivePad.modify 能否改 net。只动一个焊盘。"""
import json, os, sys, time
sys.path.insert(0,'tools/split_rebuild_20261126/reconcile')
sys.path.insert(0,'.work_b05r_route_20261202')
from edalock import eda_lock
import render_group as R

PRJ='2a6c04d9a5634c1a9af943051daac1b3'; DOC='65990a1f5e3909e3'

with eda_lock(timeout=1800,tag='probe-padnet'):
    eda=R.Eda(PRJ); w=eda.find()
    print('bridge win',w)
    if not w: raise SystemExit('no window')
    eda.win=w
    rr=eda.ex("""
    var ids = await eda.pcb_PrimitiveComponent.getAllPrimitiveId();
    var out=[];
    for(var id of (ids||[])){
      var c = await eda.pcb_PrimitiveComponent.get(id);
      if(!c) continue;
      var d = c.getState_Designator && c.getState_Designator();
      if(d==='J4') out.push({id:id, x:c.getState_X(), y:c.getState_Y()});
    }
    return {hits:out};
    """,timeout=300)
    print('J4',rr)
    # 取 J4 的一个焊盘
    rr2=eda.ex("""
    var c = await eda.pcb_PrimitiveComponent.get(%s);
    var pads = await c.getAllPads ? await c.getAllPads() : null;
    if(!pads) return {err:'no getAllPads'};
    var out=[];
    for(var p of pads){ out.push({id:p.getState_PrimitiveId(), n:p.getState_PadNumber(),
                                  net:p.getState_Net(), x:p.getState_X(), y:p.getState_Y()}); }
    return {pads:out};
    """ % json.dumps(((rr or {}).get('hits') or [{}])[0].get('id')),timeout=300)
    pads=(rr2 or {}).get('pads') or []
    print('pads',len(pads))
    tgt=[p for p in pads if p['net'] and p['net'].startswith('SPARE')][:1] or pads[:1]
    if not tgt: raise SystemExit('no pad')
    p=tgt[0]; print('目标',p)
    rr3=eda.ex("""
    var p = await eda.pcb_PrimitivePad.get(%s);
    if(!p) return {err:'nf'};
    var before = p.getState_Net();
    var ok=false, err='';
    try { ok = await eda.pcb_PrimitivePad.modify(p, {net:'PROBE_NET_Z'}); }
    catch(e){ err=String(e); }
    var q = await eda.pcb_PrimitivePad.get(%s);
    return {ok:!!ok, err:err, before:before, after:q?q.getState_Net():null};
    """ % (json.dumps(p['id']), json.dumps(p['id'])),timeout=300)
    print('modify:',rr3)
