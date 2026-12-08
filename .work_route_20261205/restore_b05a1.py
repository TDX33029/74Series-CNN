import json,os,sys,time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0,'work'); sys.path.insert(0,'.work_b05r_route_20261202')
ENV=dict(os.environ, MSYS_NO_PATHCONV='1')
import subprocess
PCB='65990a1f5e3909e3'; PROJ='2a6c04d9a5634c1a9af943051daac1b3'
def call(a,t=1800):
    r=subprocess.run(['easyeda']+a,capture_output=True,text=True,encoding='utf-8',errors='replace',env=ENV,timeout=t)
    return r.returncode,(r.stdout or '')+(r.stderr or '')
def jl(t):
    i=min([k for k in (t.find('{'),t.find('[')) if k>=0] or [-1])
    if i<0: return None
    try: return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception: return None
def win():
    rc,so=call(['health'],60); d=jl(so) or {}
    ws=d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else None
W=win(); B=['--doc',PCB,'--project',PROJ,'--window',W]
call(['project','open','--project-uuid',PROJ,'--allow-discard-unsaved','--skip-version-check','--window',W],900)
time.sleep(3)
# 1) 删掉 L2 上所有铺铜
rc,so=call(['pcb','pour-list']+B,600); pl=jl(so)
rows=(pl or {}).get('result',{}).get('pours') or (pl if isinstance(pl,list) else []) or []
ids=[p.get('primitiveId') or p.get('id') for p in rows if p.get('layer')==2]
ids=[i for i in ids if i]
print('删 L2 铺铜',len(ids))
if ids: print(' rc',call(['pcb','pour-delete','--ids',','.join(ids)]+B,900)[0])
# 2) 恢复 L2 +5V 铺铜
print('rc',call(['pcb','pour-fit','--net','+5V','--layer','2','--inset','20']+B,900)[0])
# 3) 删掉实验过孔（不在原始 dump 里的）
dump=json.load(open('.work_route_20261205/viapad/B05A_POOL1_b1/dump.json',encoding='utf-8'))
orig={(round(float(v['x']),1),round(float(v['y']),1)) for v in (dump.get('copper') or {}).get('vias') or []}
rc,so=call(['pcb','via-list','--fast']+B,900); vl=jl(so)
vrows=(vl or {}).get('result',{}).get('vias') or (vl if isinstance(vl,list) else []) or []
extra=[]
for v in vrows:
    try: x,y=round(float(v['x']),1),round(float(v['y']),1)
    except Exception: continue
    if (x,y) not in orig: extra.append(v.get('primitiveId') or v.get('id'))
extra=[e for e in extra if e]
print('删实验过孔',len(extra))
for i in range(0,len(extra),20):
    print(' rc',call(['pcb','via-delete','--ids',','.join(extra[i:i+20])]+B,900)[0])
call(['pcb','pour-rebuild']+B,2400); call(['pcb','save']+B,900); call(['doc','reload']+B,900)
rc,so=call(['pcb','drc','--json','--timeout','900']+B,1200)
d=jl(so) or {}
print('恢复后 DRC',d.get('counts'))
