const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R5079',3704.0,-166.7,90,2],
  ['R5080',3492.0,-166.7,90,2],
  ['LED_POOL1_OUT_DATA5',3845.0,-71.7,0,1],
  ['Q5042',3572.0,-71.7,0,2],
  ['R5083',3704.0,-71.7,90,2],
  ['R5084',3492.0,-71.7,90,2],
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = []; const moved = [];
for (const [des, x, y, rot, layer] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); a.setState_Layer(layer);
  await a.done();
  moved.push(des); n++;
}
return { placed: n, missing: miss, total: plan.length };
