const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R5013',3704.0,-1306.7,90,2],
  ['R5014',3492.0,-1306.7,90,2],
  ['LED_IN_DATA17',3845.0,-1211.7,0,1],
  ['Q5008',3572.0,-1211.7,0,2],
  ['R5015',3704.0,-1211.7,90,2],
  ['R5016',3492.0,-1211.7,90,2],
  ['LED_POOL1_IN_ADDR10',3845.0,-1116.7,0,1],
  ['Q5014',3624.0,-1116.7,0,2],
  ['R5027',3704.0,-1116.7,90,2],
  ['R5028',3492.0,-1116.7,90,2],
  ['LED_POOL1_IN_ADDR12',3845.0,-1021.7,0,1],
  ['Q5016',3572.0,-1021.7,0,2],
  ['R5031',3704.0,-1021.7,90,2],
  ['R5032',3492.0,-1021.7,90,2],
  ['LED_POOL1_IN_ADDR4',3845.0,-926.7,0,1],
  ['Q5019',3624.0,-926.7,0,2],
  ['R5037',3704.0,-926.7,90,2],
  ['R5038',3492.0,-926.7,90,2],
  ['LED_POOL1_OUT_ADDR0',3845.0,-831.7,0,1],
  ['Q5025',3572.0,-831.7,0,2],
  ['R5049',3704.0,-831.7,90,2],
  ['R5050',3492.0,-831.7,90,2],
  ['LED_POOL1_OUT_ADDR11',3845.0,-736.7,0,1],
  ['Q5028',3624.0,-736.7,0,2],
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
