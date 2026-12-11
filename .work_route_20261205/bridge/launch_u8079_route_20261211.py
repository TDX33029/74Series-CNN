import json, os, sys, subprocess, shutil, time, importlib.util
ROOT=r'D:\Document\tempPrj\74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0,ROOT+'/work')
spec=importlib.util.spec_from_file_location('res_all', ROOT+'/work/res_all.py'); RA=importlib.util.module_from_spec(spec); spec.loader.exec_module(RA)
b='B06A_CONV2_b3'; out=f'.work_route_20261205/out_all/{b}_u8079'; os.makedirs(out,exist_ok=True)
pre='/B06_S08_CONV2/'
targets=[f'{pre}C2_A0_{i}' for i in range(8)]+[f'{pre}C2_B0_{i}' for i in range(8)]+[f'{pre}C2_P1_{i}' for i in range(8,16)]
dump=json.load(open(f'.work_route_20261205/dumps_now/{b}.json',encoding='utf-8'))
shutil.copy(f'.work_route_20261205/dumps_now/{b}.json', f'.work_route_20261205/dumps_now/{b}.json.bak_preroute_u8079_{time.strftime("%Y%m%d_%H%M%S")}')
RA._fix_slivers(dump); dy=RA._norm_y(dump); dump['_norm']={'dy':dy}
json.dump(dump,open(f'.work_route_20261205/dumps_now/{b}.json','w',encoding='utf-8'),ensure_ascii=False)
seed=RA.seed_from_dump(dump)
print('seed type',type(seed).__name__,'len',len(seed))
sample=seed[0] if isinstance(seed,list) and seed else (list(seed.items())[0] if isinstance(seed,dict) and seed else None)
print('seed sample:',str(sample)[:400])
if isinstance(seed,list):
    seed2=[e for e in seed if e.get('net') not in targets]
else:
    seed2={k:v for k,v in seed.items() if k not in targets}
print('seed filtered',len(seed2),'from',len(seed))
json.dump(seed2,open(f'{out}/seed_minus_u8079.json','w',encoding='utf-8'),ensure_ascii=False)
json.dump(targets,open(f'{out}/only_u8079.json','w',encoding='utf-8'),ensure_ascii=False)
env=dict(os.environ,MSYS_NO_PATHCONV='1',PYTHONIOENCODING='utf-8',ROUTE_W='2.0',ROUTE_ORDER='short',ROUTE_STEP='11',ROUTE_MAX_EXPAND='8000000',ROUTE_VIA_PAD_INFLATE='18',ROUTE_PAD_INFLATE='9.5')
log=open(f'{out}/route_u8079.log','w',encoding='utf-8')
cmd=[sys.executable,'-I','.work_b04r_route_20261202/scripts/router_neg18.py','--model',f'.work_route_20261205/dumps_now/{b}.json','--seed',f'{out}/seed_minus_u8079.json','--only',f'{out}/only_u8079.json','--no-rip','--iters','4','--time','3600','--out',f'{out}/plan_u8079.json','--report',f'{out}/rep_u8079.json']
p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,cwd=ROOT)
print('pid',p.pid)
