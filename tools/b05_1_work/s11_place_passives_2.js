const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R5033',3704.0,-1680.0,90,2],
  ['R5034',3492.0,-1680.0,90,2],
  ['LED_POOL1_IN_ADDR3',3845.0,-1585.0,0,1],
  ['Q5018',3624.0,-1585.0,0,2],
  ['R5035',3704.0,-1585.0,90,2],
  ['R5036',3492.0,-1585.0,90,2],
  ['LED_POOL1_IN_ADDR5',3845.0,-1490.0,0,1],
  ['Q5020',3572.0,-1490.0,0,2],
  ['R5039',3704.0,-1490.0,90,2],
  ['R5040',3492.0,-1490.0,90,2],
  ['LED_POOL1_IN_ADDR6',3845.0,-1395.0,0,1],
  ['Q5021',3624.0,-1395.0,0,2],
  ['R5041',3704.0,-1395.0,90,2],
  ['R5042',3492.0,-1395.0,90,2],
  ['LED_POOL1_IN_ADDR7',3845.0,-1300.0,0,1],
  ['Q5022',3572.0,-1300.0,0,2],
  ['R5043',3704.0,-1300.0,90,2],
  ['R5044',3492.0,-1300.0,90,2],
  ['LED_POOL1_IN_ADDR8',3845.0,-1205.0,0,1],
  ['Q5023',3624.0,-1205.0,0,2],
  ['R5045',3704.0,-1205.0,90,2],
  ['R5046',3492.0,-1205.0,90,2],
  ['LED_POOL1_IN_ADDR9',3845.0,-1110.0,0,1],
  ['Q5024',3572.0,-1110.0,0,2],
  ['R5047',3704.0,-1110.0,90,2],
  ['R5048',3492.0,-1110.0,90,2],
  ['LED_POOL1_OUT_ADDR1',3845.0,-1015.0,0,1],
  ['Q5026',3624.0,-1015.0,0,2],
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
