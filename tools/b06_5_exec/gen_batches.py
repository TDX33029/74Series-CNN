#!/usr/bin/env python3
"""Generate batch apply JS files from plan.json for B06-5_CONV2."""
import json, os

PLAN = r"D:/Document/tempPrj/74Series-CNN/tools/plan_work/B06-5_CONV2/plan.json"
OUT = r"D:/Document/tempPrj/74Series-CNN/tools/b06_5_exec"
TARGET = '8f37d401e8303546'

plan = json.load(open(PLAN, encoding='utf-8'))
placements = plan['placements']
print('total placements:', len(placements))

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

BATCH_SIZE = 25
files = []
for i in range(0, len(placements), BATCH_SIZE):
    batch = placements[i:i+BATCH_SIZE]
    idx = i // BATCH_SIZE + 1
    fn = os.path.join(OUT, f'b{idx:02d}_apply.js')
    with open(fn, 'w', encoding='utf-8') as f:
        f.write(TPL % {'target': TARGET, 'batch': json.dumps(batch, ensure_ascii=False)})
    files.append((fn, [b['des'] for b in batch]))
    print(f'{fn}: {len(batch)} items -> {batch[0]["des"]}..{batch[-1]["des"]}')
