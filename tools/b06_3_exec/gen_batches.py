#!/usr/bin/env python3
"""按 plan.json 生成分批落地 JS（≤25 器件/批），输出到 tools/b06_3_exec/。"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, '..', 'plan_work', 'B06-3_CONV2', 'plan.json')
TARGET = '3faffcdc699b4571'

plan = json.load(open(PLAN, encoding='utf-8'))
placements = plan['placements']
assert plan['pcbUuid'] == TARGET

TPL = """const TARGET='%(target)s';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = %(batch)s;
const results=[];
for(const b of batch){
  const a = byDes[b.des] ? byDes[b.des].toAsync() : null;
  if(!a){ results.push({des:b.des, err:'NOT_FOUND'}); continue; }
  try{
    a.setState_X(b.x); a.setState_Y(b.y);
    a.setState_Rotation(b.rot);
    if(b.layer !== a.getState_Layer()) a.setState_Layer(b.layer);
    await a.done();
    results.push({des:b.des, x:a.getState_X(), y:a.getState_Y(), rot:a.getState_Rotation(), layer:a.getState_Layer()});
  }catch(e){ results.push({des:b.des, err:String(e).slice(0,80)}); }
}
return JSON.stringify({n:results.length, results:results});
"""

BATCH = 25
n_batches = (len(placements) + BATCH - 1) // BATCH
for i in range(n_batches):
    chunk = placements[i * BATCH:(i + 1) * BATCH]
    js = TPL % {'target': TARGET, 'batch': json.dumps(chunk)}
    path = os.path.join(HERE, 'b%02d_apply.js' % (i + 1))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(js)
    print(path, len(chunk))
print('total placements:', len(placements))
