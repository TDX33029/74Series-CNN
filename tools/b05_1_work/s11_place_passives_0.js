const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['LEDP1',3845.0,-3150.0,0,1],
  ['RP1',3572.0,-3150.0,90,2],
  ['LED_C1',3845.0,-2985.0,0,1],
  ['Q20014',3624.0,-2985.0,0,2],
  ['R30027',3704.0,-2985.0,90,2],
  ['R30028',3492.0,-2985.0,90,2],
  ['LED_MEM_ACK',3845.0,-2890.0,0,1],
  ['Q5011',3572.0,-2890.0,0,2],
  ['R5021',3704.0,-2890.0,90,2],
  ['R5022',3492.0,-2890.0,90,2],
  ['LED_MEM_DONE',3845.0,-2795.0,0,1],
  ['Q5010',3624.0,-2795.0,0,2],
  ['R5019',3704.0,-2795.0,90,2],
  ['R5020',3492.0,-2795.0,90,2],
  ['LED_P1_START',3845.0,-2700.0,0,1],
  ['Q20005',3572.0,-2700.0,0,2],
  ['R30009',3704.0,-2700.0,90,2],
  ['R30010',3492.0,-2700.0,90,2],
  ['LED_POOL1_BUSY',3845.0,-2605.0,0,1],
  ['Q20006',3624.0,-2605.0,0,2],
  ['R30011',3704.0,-2605.0,90,2],
  ['R30012',3492.0,-2605.0,90,2],
  ['LED_POOL1_BUSY_N',3845.0,-2510.0,0,1],
  ['Q20007',3572.0,-2510.0,0,2],
  ['R30013',3704.0,-2510.0,90,2],
  ['R30014',3492.0,-2510.0,90,2],
  ['LED_POOL1_MEM_NCE_IN',3845.0,-2415.0,0,1],
  ['Q20009',3624.0,-2415.0,0,2],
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
