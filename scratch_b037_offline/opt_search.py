#!/usr/bin/env python3
"""在方案B结构(4列: U4051/U4043同列 + 3单芯片)内网格搜索 x/y,
目标: 保持 pin_dev 在理论最小(496.4) 前提下最小化 wire_span, 并满足全部硬约束。"""
import sys
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\scratch_b037_offline')
from eval import *

GAP = 12.0
L = 1031.5
S = L + GAP  # 1043.5
pair_top, pair_bot = 'U4051', 'U4043'
lo = IDEAL[pair_top]                 # -1381.7
hi = IDEAL[pair_bot] + S             # -885.3

def build(xs, ytop):
    ybot = ytop - S
    return {
      pair_top:{'x':xs[0],'y':round(ytop,1),'rot':90,'layer':1},
      pair_bot:{'x':xs[0],'y':round(ybot,1),'rot':90,'layer':1},
      'U4045':{'x':xs[1],'y':round(IDEAL['U4045'],1),'rot':90,'layer':1},
      'U4052':{'x':xs[2],'y':round(IDEAL['U4052'],1),'rot':90,'layer':1},
      'U4046':{'x':xs[3],'y':round(IDEAL['U4046'],1),'rot':90,'layer':1},
    }

best=None
for x0 in [440,480,520,540,560,600]:
    for pitch in [380,390,400,420,450,500,550]:
        xs=[x0+i*pitch for i in range(4)]
        # 越界/背面包带(x<=3000)保护
        if max(xs) > 2900: continue
        for ytop in [lo + (hi-lo)*k/40 for k in range(41)]:
            lay=build(xs,ytop)
            pd=pin_dev(lay)[0]
            if pd > 496.6+1e-6: continue
            if same_layer_pad_clear(lay) or bounds_check(lay) or body_overlap(lay): continue
            ws=wire_span(lay)
            key=(round(ws,2), round(pd,2))
            if best is None or key<best[0]:
                best=(key, xs[:], round(ytop,1), lay)

print('=== 最优方案B参数 ===')
key,xs,ytop,lay=best
print('xs=',xs,'ytop(pair)=',ytop,'ybot=',round(ytop-S,1))
print('pin_dev=%.1f wire_span=%.0f'%(key[1],key[0]))
evaluate(lay)

import json
out=r'D:\Document\tempPrj\74Series-CNN\scratch_b037_offline\bestB.json'
json.dump(lay,open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',out)
