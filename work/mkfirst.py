import json,sys,os
sys.path.insert(0,'.work_b04r_route_20261202/scripts')
import router_v18 as R
model_path,outdir,thr=sys.argv[1],sys.argv[2],float(sys.argv[3])
mm=R.Model(model_path)
tgt=set(json.load(open(os.path.join(outdir,'c_targets.json'),encoding='utf-8')))
first=[]
info={}
for n in tgt:
    pins=mm.nets.get(n) or []
    if len(pins)<2: continue
    edges=R.mst_edges(pins)
    dmax=max(e[2] for e in edges)
    info[n]=dmax
    if dmax>=thr: first.append(n)
json.dump(sorted(first),open(os.path.join(outdir,'first.json'),'w'),indent=1)
print(len(tgt),'targets;',len(first),'long (>=%d)'%thr)
for n in sorted(info,key=lambda k:-info[k])[:8]: print(f'   {n} max_edge {info[n]:.0f}')
