const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R5051',3704.0,-1015.0,90,2],
  ['R5052',3492.0,-1015.0,90,2],
  ['LED_POOL1_OUT_ADDR10',3845.0,-920.0,0,1],
  ['Q5027',3572.0,-920.0,0,2],
  ['R5053',3704.0,-920.0,90,2],
  ['R5054',3492.0,-920.0,90,2],
  ['LED_POOL1_OUT_ADDR2',3845.0,-825.0,0,1],
  ['Q5029',3624.0,-825.0,0,2],
  ['R5057',3704.0,-825.0,90,2],
  ['R5058',3492.0,-825.0,90,2],
  ['LED_POOL1_OUT_ADDR3',3845.0,-730.0,0,1],
  ['Q5030',3572.0,-730.0,0,2],
  ['R5059',3704.0,-730.0,90,2],
  ['R5060',3492.0,-730.0,90,2],
  ['LED_POOL1_OUT_ADDR4',3845.0,-635.0,0,1],
  ['Q5031',3624.0,-635.0,0,2],
  ['R5061',3704.0,-635.0,90,2],
  ['R5062',3492.0,-635.0,90,2],
  ['LED_POOL1_OUT_ADDR5',3845.0,-540.0,0,1],
  ['Q5032',3572.0,-540.0,0,2],
  ['R5063',3704.0,-540.0,90,2],
  ['R5064',3492.0,-540.0,90,2],
  ['LED_POOL1_OUT_DATA1',3845.0,-445.0,0,1],
  ['Q5038',3624.0,-445.0,0,2],
  ['R5075',3704.0,-445.0,90,2],
  ['R5076',3492.0,-445.0,90,2],
  ['LED_POOL1_OUT_DATA2',3845.0,-350.0,0,1],
  ['Q5039',3572.0,-350.0,0,2],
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
