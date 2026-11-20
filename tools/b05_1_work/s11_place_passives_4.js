const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R5077',3704.0,-350.0,90,2],
  ['R5078',3492.0,-350.0,90,2],
  ['LED_POOL1_OUT_DATA4',3845.0,-255.0,0,1],
  ['Q5041',3624.0,-255.0,0,2],
  ['R5081',3704.0,-255.0,90,2],
  ['R5082',3492.0,-255.0,90,2],
  ['LED_POOL1_OUT_DATA6',3845.0,-160.0,0,1],
  ['Q20001',3572.0,-160.0,0,2],
  ['R30001',3704.0,-160.0,90,2],
  ['R30002',3492.0,-160.0,90,2],
  ['LED_POOL1_OUT_DATA7',3845.0,-65.0,0,1],
  ['Q20002',3624.0,-65.0,0,2],
  ['R30003',3704.0,-65.0,90,2],
  ['R30004',3492.0,-65.0,90,2],
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = [];
for (const [des, x, y, rot, layer] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(layer);
  await a.done();
  n++;
}
return { placed: n, missing: miss, total: plan.length };
