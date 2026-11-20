const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R5001',3704.0,-1876.7,90,2],
  ['R5002',3492.0,-1876.7,90,2],
  ['LED_IN_DATA11',3845.0,-1781.7,0,1],
  ['Q5002',3572.0,-1781.7,0,2],
  ['R5003',3704.0,-1781.7,90,2],
  ['R5004',3492.0,-1781.7,90,2],
  ['LED_IN_DATA12',3845.0,-1686.7,0,1],
  ['Q5003',3624.0,-1686.7,0,2],
  ['R5005',3704.0,-1686.7,90,2],
  ['R5006',3492.0,-1686.7,90,2],
  ['LED_IN_DATA13',3845.0,-1591.7,0,1],
  ['Q5004',3572.0,-1591.7,0,2],
  ['R5007',3704.0,-1591.7,90,2],
  ['R5008',3492.0,-1591.7,90,2],
  ['LED_IN_DATA14',3845.0,-1496.7,0,1],
  ['Q5005',3624.0,-1496.7,0,2],
  ['R5009',3704.0,-1496.7,90,2],
  ['R5010',3492.0,-1496.7,90,2],
  ['LED_IN_DATA15',3845.0,-1401.7,0,1],
  ['Q5006',3572.0,-1401.7,0,2],
  ['R5011',3704.0,-1401.7,90,2],
  ['R5012',3492.0,-1401.7,90,2],
  ['LED_IN_DATA16',3845.0,-1306.7,0,1],
  ['Q5007',3624.0,-1306.7,0,2],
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
