import json, os

WS = os.path.dirname(os.path.abspath(__file__))
PLAN = 'D:/Document/tempPrj/74Series-CNN/tools/plan_work/B06-4_CONV2/plan.json'

with open(PLAN) as f:
    plan = json.load(f)
pl = plan['placements']
print('total placements:', len(pl))

# sanity: no J designators
j_items = [p for p in pl if p['des'].startswith('J')]
print('J designators in plan (must be none):', [p['des'] for p in j_items])

BATCH = 25
tmpl = """const TARGET='8b2be0a7c5d0d05d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if(!doc||doc.uuid!==TARGET) return JSON.stringify({__error:'ABORT: wrong document '+(doc&&doc.uuid)});
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for(const c of comps) byDes[c.getState_Designator()] = c;
const batch = %s;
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

nbatch = 0
for i in range(0, len(pl), BATCH):
    nbatch += 1
    batch = pl[i:i+BATCH]
    items = [{'des': p['des'], 'x': p['x'], 'y': p['y'], 'rot': p['rot'], 'layer': p['layer']} for p in batch]
    fn = os.path.join(WS, 'b%02d_apply.js' % nbatch)
    with open(fn, 'w') as f:
        f.write(tmpl % json.dumps(items, ensure_ascii=False))
    print(fn, 'items:', len(items), 'first:', items[0]['des'], 'last:', items[-1]['des'])
print('batches:', nbatch)
