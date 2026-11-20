const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['U13001',390.0,-509.75,90],
  ['U5012',390.0,-1397.2,90],
  ['U5014',956.97,-405.3,90],
  ['U5013',956.97,-1189.3,90],
  ['U5015',1523.44,-405.3,90],
  ['U5010',1523.44,-1292.25,90],
  ['U5011',2100.66,-509.75,90],
  ['U5017',2100.66,-1501.15,90],
  ['U5020',2673.93,-405.3,90],
  ['U5021',2673.93,-1189.3,90],
  ['U5024',2673.93,-1973.3,90],
  ['U5025',2673.93,-2757.3,90],
  ['U5026',3244.7,-407.25,90],
  ['U5027',3244.7,-1194.15,90],
  ['U5028',3244.7,-1981.05,90],
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = [];
for (const [des, x, y, rot] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot);
  await a.done(); n++;
}
return { placed: n, missing: miss, total: plan.length };
