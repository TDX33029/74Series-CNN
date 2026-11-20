const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
  ['LEDP1',3845.0,-3156.7,0,1],
  ['RP1',3572.0,-3156.7,90,2],
  ['LED_CLK',3845.0,-2991.7,0,1],
  ['Q20003',3572.0,-2991.7,0,2],
  ['R30005',3704.0,-2991.7,90,2],
  ['R30006',3492.0,-2991.7,90,2],
  ['LED_P1_DONE',3845.0,-2896.7,0,1],
  ['Q20004',3624.0,-2896.7,0,2],
  ['R30007',3704.0,-2896.7,90,2],
  ['R30008',3492.0,-2896.7,90,2],
  ['LED_POOL1_MEM_REQ',3845.0,-2801.7,0,1],
  ['Q20011',3572.0,-2801.7,0,2],
  ['R30021',3704.0,-2801.7,90,2],
  ['R30022',3492.0,-2801.7,90,2],
  ['LED_POOL1_MEM_WE',3845.0,-2706.7,0,1],
  ['Q20008',3624.0,-2706.7,0,2],
  ['R30015',3704.0,-2706.7,90,2],
  ['R30016',3492.0,-2706.7,90,2],
  ['LED_RESET_N',3845.0,-2611.7,0,1],
  ['Q5009',3572.0,-2611.7,0,2],
  ['R5017',3704.0,-2611.7,90,2],
  ['R5018',3492.0,-2611.7,90,2],
  ['LED_ADC2',3845.0,-2446.7,0,1],
  ['Q20013',3624.0,-2446.7,0,2],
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
