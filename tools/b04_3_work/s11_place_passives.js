const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 ['LEDP1',3847.0,-3146.0,0,1],
 ['LED_ACC15',3847.0,-2964.0,0,1],
 ['LED_ACCSUM_C0',3847.0,-2843.0,0,1],
 ['LED_ACCSUM_C1',3847.0,-2722.0,0,1],
 ['LED_ACC_MR_N',3847.0,-2601.0,0,1],
 ['LED_S34_C0',3847.0,-2480.0,0,1],
 ['LED_S34_C1',3847.0,-2359.0,0,1],
 ['LED_SAT_FLAG',3847.0,-2238.0,0,1],
 ['LED_SHIFT_EN',3847.0,-2117.0,0,1],
 ['LED_A2_D0',3847.0,-1935.0,0,1],
 ['LED_A2_D1',3847.0,-1814.0,0,1],
 ['LED_A2_D2',3847.0,-1693.0,0,1],
 ['LED_PSUM0',3847.0,-1572.0,0,1],
 ['LED_PSUM1',3847.0,-1451.0,0,1],
 ['LED_PSUM2',3847.0,-1330.0,0,1],
 ['LED_PSUM3',3847.0,-1209.0,0,1],
 ['LED_PSUM4',3847.0,-1088.0,0,1],
 ['LED_PSUM5',3847.0,-967.0,0,1],
 ['LED_PSUM6',3847.0,-846.0,0,1],
 ['LED_PSUM7',3847.0,-725.0,0,1],
 ['LED_PSUM_C0',3847.0,-604.0,0,1],
 ['Q21011',3412.66,-2964.0,90,2],
 ['R31022',3379.0,-2964.0,0,2],
 ['R31021',3446.0,-2964.0,0,2],
 ['Q1',3412.66,-2843.0,90,2],
 ['R31031',3379.0,-2843.0,0,2],
 ['R31030',3446.0,-2843.0,0,2],
 ['Q21019',3412.66,-2722.0,90,2],
 ['R7',3379.0,-2722.0,0,2],
 ['R6',3446.0,-2722.0,0,2]
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[String(c.getState_Designator())] = c;
const missing=[];
for (const [des,x,y,r,l] of plan) {
  const c = byDes[des];
  if (!c) { missing.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(r); a.setState_Layer(l);
  await a.done();
}
const rb = plan.map(([des,x,y,r,l])=>{
  const c=byDes[des];
  return {d:des,x:+c.getState_X().toFixed(2),y:+c.getState_Y().toFixed(2),r:c.getState_Rotation(),l:c.getState_Layer()};
});
const bad = rb.filter(o=>{const p=plan.find(z=>z[0]===o.d); return Math.abs(p[1]-o.x)>0.5||Math.abs(p[2]-o.y)>0.5||p[3]!==o.r||p[4]!==o.l;});
return {batch:1, placed:plan.length, missing, bad, rb};
