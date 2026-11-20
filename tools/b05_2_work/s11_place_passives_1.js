const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R30025',3704.0,-2446.7,90,2],
  ['R30026',3492.0,-2446.7,90,2],
  ['LED_DATA0',3845.0,-2351.7,0,1],
  ['Q5043',3572.0,-2351.7,0,2],
  ['R5085',3704.0,-2351.7,90,2],
  ['R5086',3492.0,-2351.7,90,2],
  ['LED_DATA1',3845.0,-2256.7,0,1],
  ['Q5044',3624.0,-2256.7,0,2],
  ['R5087',3704.0,-2256.7,90,2],
  ['R5088',3492.0,-2256.7,90,2],
  ['LED_DATA2',3845.0,-2161.7,0,1],
  ['Q5045',3572.0,-2161.7,0,2],
  ['R5089',3704.0,-2161.7,90,2],
  ['R5090',3492.0,-2161.7,90,2],
  ['LED_DATA3',3845.0,-2066.7,0,1],
  ['Q5046',3624.0,-2066.7,0,2],
  ['R5091',3704.0,-2066.7,90,2],
  ['R5092',3492.0,-2066.7,90,2],
  ['LED_DATA5',3845.0,-1971.7,0,1],
  ['Q5048',3572.0,-1971.7,0,2],
  ['R5095',3704.0,-1971.7,90,2],
  ['R5096',3492.0,-1971.7,90,2],
  ['LED_IN_DATA10',3845.0,-1876.7,0,1],
  ['Q5001',3624.0,-1876.7,0,2],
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
