const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['R30017',3704.0,-2415.0,90,2],
  ['R30018',3492.0,-2415.0,90,2],
  ['LED_POOL1_MEM_NCE_OUT',3845.0,-2320.0,0,1],
  ['Q20010',3572.0,-2320.0,0,2],
  ['R30019',3704.0,-2320.0,90,2],
  ['R30020',3492.0,-2320.0,90,2],
  ['LED_ADC1',3845.0,-2155.0,0,1],
  ['Q20012',3624.0,-2155.0,0,2],
  ['R30023',3704.0,-2155.0,90,2],
  ['R30024',3492.0,-2155.0,90,2],
  ['LED_DATA4',3845.0,-2060.0,0,1],
  ['Q5047',3572.0,-2060.0,0,2],
  ['R5093',3704.0,-2060.0,90,2],
  ['R5094',3492.0,-2060.0,90,2],
  ['LED_POOL1_IN_ADDR0',3845.0,-1965.0,0,1],
  ['Q5012',3624.0,-1965.0,0,2],
  ['R5023',3704.0,-1965.0,90,2],
  ['R5024',3492.0,-1965.0,90,2],
  ['LED_POOL1_IN_ADDR1',3845.0,-1870.0,0,1],
  ['Q5013',3572.0,-1870.0,0,2],
  ['R5025',3704.0,-1870.0,90,2],
  ['R5026',3492.0,-1870.0,90,2],
  ['LED_POOL1_IN_ADDR11',3845.0,-1775.0,0,1],
  ['Q5015',3624.0,-1775.0,0,2],
  ['R5029',3704.0,-1775.0,90,2],
  ['R5030',3492.0,-1775.0,90,2],
  ['LED_POOL1_IN_ADDR2',3845.0,-1680.0,0,1],
  ['Q5017',3572.0,-1680.0,0,2],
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
