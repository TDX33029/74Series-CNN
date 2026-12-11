import json, os, sys, subprocess, shutil, time, importlib.util
ROOT=r'D:\Document\tempPrj\74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0,ROOT+'/work')
spec=importlib.util.spec_from_file_location('res_all', ROOT+'/work/res_all.py'); RA=importlib.util.module_from_spec(spec); spec.loader.exec_module(RA)
b='B06A_CONV2_b3'; out=f'.work_route_20261205/out_all/{b}_u8079b'; os.makedirs(out,exist_ok=True)
pre='/B06_S08_CONV2/'
targets=[f'{pre}C2_A0_{i}' for i in range(8)]+[f'{pre}C2_B0_{i}' for i in range(8)]+[f'{pre}C2_P1_{i}' for i in range(8,16)]+[f'{pre}C2_S34_1',f'{pre}C2_S34_3']
dump=json.load(open(f'.work_route_20261205/dumps_now/{b}.json',encoding='utf-8'))
seed=RA.seed_from_dump(dump)
seed2=[e for e in seed if e.get('net') not in targets]
print('seed',len(seed),'->',len(seed2))
json.dump(seed2,open(f'{out}/seed_minus26.json','w',encoding='utf-8'),ensure_ascii=False)
json.dump(targets,open(f'{out}/only26.json','w',encoding='utf-8'),ensure_ascii=False)
env=dict(os.environ,MSYS_NO_PATHCONV='1',PYTHONIOENCODING='utf-8',ROUTE_W='2.0',ROUTE_ORDER='short',ROUTE_STEP='11',ROUTE_MAX_EXPAND='8000000',ROUTE_VIA_PAD_INFLATE='18',ROUTE_PAD_INFLATE='9.5')
log=open(f'{out}/route26.log','w',encoding='utf-8')
cmd=[sys.executable,'-I','.work_b04r_route_20261202/scripts/router_neg18.py','--model',f'.work_route_20261205/dumps_now/{b}.json','--seed',f'{out}/seed_minus26.json','--only',f'{out}/only26.json','--no-rip','--iters','4','--time','3600','--out',f'{out}/plan26.json','--report',f'{out}/rep26.json']
p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,cwd=ROOT)
print('pid',p.pid)
