#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读诊断: 对比B06b3与B09b5的pour-list全字段 + Layer方法枚举。用法: EDA_WINDOW=<id> python pour_diag_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='pour-diag'):
    win=PF.window(); print('win',win,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    for board in ['B06A_CONV2_b3','B09A_FC2_b5']:
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
        time.sleep(3); PF.open_doc_api(pcb,win)
        print(board,'ready',PF.ready(base,pcb,proj,win),flush=True)
        rc,so=PF.call(['pcb','pour-list']+base,600)
        d=PF.jl(so) or {}
        for p in ((d.get('result') or {}).get('pours') or []):
            print(' pour:',{k:p.get(k) for k in list(p.keys())[:14]},flush=True)
        v=ex("var o=eda.pcb_Layer; var names=[]; var x=o; while(x){names=names.concat(Object.getOwnPropertyNames(x)); x=Object.getPrototypeOf(x);} var u=[]; for(var i=0;i<names.length;i++){if(u.indexOf(names[i])<0)u.push(names[i]);} return JSON.stringify(u.filter(function(n){return n.indexOf('tate')>=0||n.indexOf('et')>=0;}));")
        print(' Layer methods:',v,flush=True)
        v=ex("try{return String(eda.pcb_Layer.getTheNumberOfCopperLayers());}catch(e){return 'ERR '+String(e);}")
        print(' copperLayers:',v,flush=True)
print('DONE')
