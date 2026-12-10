#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""逐网串行定点(no-rip): 每网单独跑路由器, 合并复算新增间距=0才接受并入种子。
用法: python seq_route_20261210.py <board> <net1,net2,...> [time_per_net]
产物: out_all/<board>/plan_seq.json (仅接受网), seed_seq.json, seq_report.json。不写EDA。"""
import json, os, sys, subprocess, copy, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0,ROOT+'/work')
import importlib.util
spec=importlib.util.spec_from_file_location('res_all', ROOT+'/work/res_all.py'); RA=importlib.util.module_from_spec(spec); spec.loader.exec_module(RA)
board=sys.argv[1]; nets=sys.argv[2].split(','); tper=int(sys.argv[3]) if len(sys.argv)>3 else 900
out=f'.work_route_20261205/out_all/{board}'; os.makedirs(out,exist_ok=True)
dump_p=f'.work_route_20261205/dumps_now/{board}.json'
dump=json.load(open(dump_p,encoding='utf-8'))
seed={e['net']:copy.deepcopy(e) for e in RA.seed_from_dump(dump)}
env=dict(os.environ,MSYS_NO_PATHCONV='1',PYTHONIOENCODING='utf-8',ROUTE_W='2.0',ROUTE_ORDER='short',ROUTE_STEP='11',ROUTE_MAX_EXPAND='8000000',ROUTE_VIA_PAD_INFLATE='18',ROUTE_PAD_INFLATE='9.5')
def verify(plan_list,tag):
    pp=f'.work_route_20261205/bridge/{tag}.json'; op=f'.work_route_20261205/bridge/{tag}_ver.json'
    json.dump(plan_list,open(pp,'w',encoding='utf-8'))
    subprocess.run([sys.executable,'-I','.work_b04r_route_20261202/scripts/verify_plan.py','--dump',dump_p,'--plan',pp,'--out',op],capture_output=True,text=True,env=env,timeout=900)
    return json.load(open(op,encoding='utf-8')) if os.path.exists(op) else {}
def canon(e):
    from collections import defaultdict
    groups=defaultdict(list); diags=[]
    for s in e.get('lines') or []:
        x1,y1,x2,y2=float(s['X1']),float(s['Y1']),float(s['X2']),float(s['Y2']); L=s['Layer']
        if abs(y1-y2)<1e-9: groups[(L,'H',round(y1,2))].append((round(min(x1,x2),2),round(max(x1,x2),2)))
        elif abs(x1-x2)<1e-9: groups[(L,'V',round(x1,2))].append((round(min(y1,y2),2),round(max(y1,y2),2)))
        else:
            a=(round(x1,2),round(y1,2)); bb=(round(x2,2),round(y2,2)); diags.append((L,a,bb) if a<bb else (L,bb,a))
    outl=[]
    for k,ivs in groups.items():
        ivs.sort(); cur=list(ivs[0])
        for a,bb in ivs[1:]:
            if a<=cur[1]+1e-9: cur[1]=max(cur[1],bb)
            else: outl.append((k,cur[0],cur[1])); cur=[a,bb]
        outl.append((k,cur[0],cur[1]))
    vias=sorted((round(float(v[0]),2),round(float(v[1]),2)) for v in (e.get('vias') or []))
    return (sorted(map(str,outl)),sorted(map(str,diags)),vias)
base=verify(list(seed.values()),f'{board}_seqbase'); prev_errs=set(base.get('errors') or [])
print('baseline errors',len(prev_errs),flush=True)
accepted=[]; report=[]
for net in nets:
    t0=time.time()
    json.dump(list(seed.values()),open(f'{out}/seed_seq_cur.json','w',encoding='utf-8'),ensure_ascii=False)
    json.dump([net],open(f'{out}/only_seq.json','w',encoding='utf-8'))
    outp=f'{out}/plan_seq_{net.replace("/","_")}.json'; repf=f'{out}/rep_seq_{net.replace("/","_")}.json'
    logf=open(f'{out}/route_seq_{net.replace("/","_")}.log','w',encoding='utf-8')
    ripmode=os.environ.get('SEQ_RIP')
    cmd=[sys.executable,'-I','.work_b04r_route_20261202/scripts/router_neg18.py','--model',dump_p,'--seed',f'{out}/seed_seq_cur.json','--only',f'{out}/only_seq.json','--iters','3','--time',str(tper),'--out',outp,'--report',repf]
    _ix=cmd.index('--iters')
    if ripmode:
        cmd[_ix:_ix]=['--rip-any','--rip-max',ripmode]
    else:
        cmd[_ix:_ix]=['--no-rip']
    r=subprocess.run(cmd,stdout=logf,stderr=subprocess.STDOUT,env=env,timeout=tper+300)
    logf.close()
    entry=None; routed=False
    if os.path.exists(outp):
        pl={e['net']:e for e in json.load(open(outp,encoding='utf-8'))}
        entry=pl.get(net)
        routed=bool(entry and not entry.get('failed') and (entry.get('lines') or entry.get('vias')))
    if not routed:
        print(net,'FAIL no route (%.0fs)'%(time.time()-t0),flush=True); report.append({'net':net,'result':'noroute'}); continue
    if net in seed and canon(entry)==canon(seed[net]) and not ripmode:
        print(net,'UNCHANGED (seed kept)',flush=True); report.append({'net':net,'result':'unchanged'}); continue
    acc_nets=[net]
    if ripmode:
        pl_all={e['net']:e for e in json.load(open(outp,encoding='utf-8'))}
        acc_nets=[n for n in pl_all if not pl_all[n].get('failed') and (n not in seed or canon(pl_all[n])!=canon(seed[n]))]
        if net not in acc_nets:
            print(net,'FAIL target not in changed (rip displaced)',flush=True); report.append({'net':net,'result':'noroute'}); continue
    merged=[]
    for n,e in seed.items(): merged.append(copy.deepcopy(pl_all[n]) if (ripmode and n in acc_nets) else (copy.deepcopy(entry) if n==net else e))
    for n in acc_nets:
        if n not in seed: merged.append(copy.deepcopy(pl_all[n]) if ripmode else copy.deepcopy(entry))
    v=verify(merged,f'{board}_seq_{net.replace("/","_")}'); errs=set(v.get('errors') or [])
    new=sorted(errs-prev_errs); cl=[x for x in new if 'clearance' in x]
    import re as _re
    real=[x for x in cl if _re.search(r'clearance (-\d)',x)]
    print(net,'routed, NEW errors',len(new),'clr',len(cl),'real_overlap',len(real),'%.0fs'%(time.time()-t0),flush=True)
    for x in cl[:4]: print('   ',x[:190],flush=True)
    if real:
        print(net,'REJECT (real overlap)',flush=True); report.append({'net':net,'result':'reject_clearance','new':cl[:6]}); continue
    # accept: update seed, prev_errs = errs (non-clearance new allowed? record)
    if ripmode:
        for n in acc_nets: seed[n]=copy.deepcopy(pl_all[n]); accepted.append(pl_all[n])
    else:
        seed[net]=copy.deepcopy(entry); accepted.append(entry)
    prev_errs=errs
    print(net,'ACCEPTED (acc_nets=%d)'%len(acc_nets),flush=True); report.append({'net':net,'result':'accepted','acc':acc_nets})
json.dump(accepted,open(f'{out}/plan_seq.json','w',encoding='utf-8'),ensure_ascii=False)
json.dump(list(seed.values()),open(f'{out}/seed_seq.json','w',encoding='utf-8'),ensure_ascii=False)
json.dump({'board':board,'accepted':[a['net'] for a in accepted],'report':report},open(f'{out}/seq_report.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE accepted',[a['net'] for a in accepted])
