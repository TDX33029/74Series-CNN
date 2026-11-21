#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""穷举式贪心修复: 对每个重叠芯片尝试全板网格位置(rot 0/90), 选使硬违规最少者。纯离线。"""
import json,os,time
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve6.py',encoding='utf-8').read().split('def main()')[0]
exec(src)

cands=[]
for f in ['refine2_debug.json','refine_debug.json','solve6_debug.json']:
    p=ROOT+'/scratch_b063_redo2/'+f
    if os.path.exists(p):
        d=json.load(open(p,encoding='utf-8'))
        cands.append((d['st']['hard'],d['st']['thsmd_min'],d['pos']))
# 也读当前 layout.json
lay=json.load(open(OUT,encoding='utf-8'))
cands.append((999,0,{k:[v['x'],v['y'],v['rot']] for k,v in lay.items()}))
cands.sort(key=lambda z:(z[0],-z[1]))
pos={k:tuple(v) for k,v in cands[0][2].items()}
print('start hard',cands[0][0],evaluate(pos)[1])

def ovl(p):
    bs={k:chip_body(k,*p[k]) for k in p}
    out=[]
    for i,a in enumerate(UD):
        for b in UD[i+1:]:
            A=B_=bs[a];B=bs[b]
            ox=min(A[2],B[2])-max(A[0],B[0]);oy=min(A[3],B[3])-max(A[1],B[1])
            if ox>0 and oy>0 and ox*oy>4:out.append((a,b))
    return out

# 预生成候选位置(按 rot 分别)
cand_pos={'90':[],'0':[]}
for rot in ('90','0'):
    for x in range(260,3001,100):
        for y in range(-3020,-179,100):
            cand_pos[rot].append((float(x),float(y),int(rot)))

t0=time.time()
for roundno in range(12):
    st=evaluate(pos)[1]
    if st['hard']==0:break
    pairs=ovl(pos)
    if not pairs:break
    # 涉及重叠的芯片(按出现次数)
    cnt={}
    for a,b in pairs:
        cnt[a]=cnt.get(a,0)+1;cnt[b]=cnt.get(b,0)+1
    chips=sorted(cnt,key=lambda k:-cnt[k])
    improved=False
    for dsel in chips[:6]:
        cur_sc=evaluate(pos)[0]
        bestp=None;bestsc=cur_sc;bestst=None
        old=pos[dsel]
        for cand in cand_pos['90']+cand_pos['0']:
            x,y,rot=cand
            u=U[dsel];rr=abs(rot)%180;w,h=(u['W'],u['L']) if rr==90 else (u['L'],u['W'])
            if x-w/2<205 or x+w/2>3390 or y-h/2>=-12 or y+h/2<=-3215:continue
            pos[dsel]=cand
            sc,stt=evaluate(pos)
            if sc<bestsc-1e-6:
                bestsc=sc;bestp=cand;bestst=stt
        pos[dsel]=bestp if bestp is not None else old
        if bestp is not None:improved=True
        print(f'round{roundno} moved {dsel} {old}->{bestp} hard={evaluate(pos)[1]["hard"]} t={time.time()-t0:.0f}s',flush=True)
        if evaluate(pos)[1]['hard']==0:break
    if not improved:break

st=evaluate(pos)[1]
print('FINAL',st,'ovl',ovl(pos))
lay={k:{'x':pos[k][0],'y':pos[k][1],'rot':pos[k][2],'layer':1} for k in sorted(pos)}
json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'st':st,'pos':{k:list(pos[k]) for k in sorted(pos)},'ovl':ovl(pos)},
          open(ROOT+'/scratch_b063_redo2/greedy_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
