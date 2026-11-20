const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R5055',3704.0,-736.7,90,2],
  ['R5056',3492.0,-736.7,90,2],
  ['LED_POOL1_OUT_ADDR6',3845.0,-641.7,0,1],
  ['Q5033',3572.0,-641.7,0,2],
  ['R5065',3704.0,-641.7,90,2],
  ['R5066',3492.0,-641.7,90,2],
  ['LED_POOL1_OUT_ADDR7',3845.0,-546.7,0,1],
  ['Q5034',3624.0,-546.7,0,2],
  ['R5067',3704.0,-546.7,90,2],
  ['R5068',3492.0,-546.7,90,2],
  ['LED_POOL1_OUT_ADDR8',3845.0,-451.7,0,1],
  ['Q5035',3572.0,-451.7,0,2],
  ['R5069',3704.0,-451.7,90,2],
  ['R5070',3492.0,-451.7,90,2],
  ['LED_POOL1_OUT_ADDR9',3845.0,-356.7,0,1],
  ['Q5036',3624.0,-356.7,0,2],
  ['R5071',3704.0,-356.7,90,2],
  ['R5072',3492.0,-356.7,90,2],
  ['LED_POOL1_OUT_DATA0',3845.0,-261.7,0,1],
  ['Q5037',3572.0,-261.7,0,2],
  ['R5073',3704.0,-261.7,90,2],
  ['R5074',3492.0,-261.7,90,2],
  ['LED_POOL1_OUT_DATA3',3845.0,-166.7,0,1],
  ['Q5040',3624.0,-166.7,0,2],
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
