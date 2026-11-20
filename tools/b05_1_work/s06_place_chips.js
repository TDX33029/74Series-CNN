const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['U5022',375.0,-411.3,90],
  ['U5023',375.0,-1194.3,90],
  ['U5018',375.0,-1977.3,90],
  ['U5019',375.0,-2760.3,90],
  ['U5016',769.98,-515.25,90],
  ['U5030',769.98,-1350.25,90],
  ['U5031',769.98,-2039.15,90],
  ['U5032',769.98,-2737.85,90],
  ['U5029',1184.26,-515.25,90],
  ['U5041',1184.26,-1352.2,90],
  ['U5044',1184.26,-2043.05,90],
  ['U5042',1184.26,-2741.75,90],
  ['U5005',1592.29,-514.25,90],
  ['U5006',1592.29,-1503.15,90],
  ['U5007',1592.29,-2492.05,90],
  ['U5001',1989.26,-413.25,90],
  ['U5002',1989.26,-1200.15,90],
  ['U5003',1989.26,-1987.05,90],
  ['U5004',1989.26,-2773.95,90],
  ['U5039',2399.99,-515.75,90],
  ['U5033',2399.99,-1353.2,90],
  ['U5034',2399.99,-2036.2,90],
  ['U5035',2399.99,-2719.2,90],
  ['U5008',2817.82,-361.3,90],
  ['U5036',2817.82,-1044.3,90],
  ['U5037',2817.82,-1727.3,90],
  ['U5038',2817.82,-2410.3,90],
  ['U5009',3235.65,-361.3,90],
  ['U5040',3235.65,-1044.3,90],
  ['U5043',3235.65,-1727.3,90],
  ['U5045',3235.65,-2410.3,90],
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = [];
for (const [des, x, y, rot] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot);
  await a.done();
  n++;
}
return { placed: n, missing: miss, total: plan.length };
