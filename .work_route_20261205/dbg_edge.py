import sys,os,json
sys.path.insert(0,'cloud/job/lib')
os.environ['DEBUG_SEAL']='1'
import router_v18 as R
mp='.work_route_20261205/dumps/B01_SUPERVISOR.json'
model=R.Model(mp)
m=R.build_masks(model)
print('pads',len(model.pads),'nets',len(model.net_id))
# 找 DONE 网的两个焊盘
cand=[p for p in model.pads if (p.get('net') or '')=='DONE']
print('DONE pads',[(p['des'],p['pad'],p['layer'],p['x'],p['y'],p['nid']) for p in cand])
nid=model.net_id['DONE']
ok,vok=R.build_ok(m,nid)
n=R.NX; ny=R.NY
for p in cand[:2]:
    ix=int(round(p['x']/R.STEP)); iy=int(round(p['y']/R.STEP))
    print('pad',p['des'],p['pad'],'cell',ix,iy,'ok',bool(ok[R.LIDX[1],iy,ix]),'vok',bool(vok[iy,ix]))
    print('  neighbors ok L1:',[bool(ok[R.LIDX[1],iy+dy,ix+dx]) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))])
