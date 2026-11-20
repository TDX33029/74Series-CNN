const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 ['R31033',3677.0,-2762.0,0,2],
 ['R31032',3677.0,-2682.0,0,2],
 ['Q21020',3412.66,-2601.0,90,2],
 ['R31035',3379.0,-2601.0,0,2],
 ['R8',3446.0,-2601.0,0,2],
 ['R31034',3677.0,-2561.0,0,2],
 ['Q21012',3412.66,-2480.0,90,2],
 ['R1',3379.0,-2480.0,0,2],
 ['R31023',3446.0,-2480.0,0,2],
 ['Q21013',3412.66,-2359.0,90,2],
 ['R2',3379.0,-2359.0,0,2],
 ['R31024',3446.0,-2359.0,0,2],
 ['Q21017',3412.66,-2238.0,90,2],
 ['R31029',3379.0,-2238.0,0,2],
 ['R31028',3446.0,-2238.0,0,2],
 ['Q21021',3412.66,-2117.0,90,2],
 ['R31037',3379.0,-2117.0,0,2],
 ['R31036',3446.0,-2117.0,0,2],
 ['Q21014',3412.66,-1935.0,90,2],
 ['R3',3379.0,-1935.0,0,2],
 ['R31025',3446.0,-1935.0,0,2],
 ['Q21015',3412.66,-1814.0,90,2],
 ['R4',3379.0,-1814.0,0,2],
 ['R31026',3446.0,-1814.0,0,2],
 ['Q21016',3412.66,-1693.0,90,2],
 ['R5',3379.0,-1693.0,0,2],
 ['R31027',3446.0,-1693.0,0,2],
 ['Q21022',3412.66,-1572.0,90,2],
 ['R31039',3379.0,-1572.0,0,2],
 ['R31038',3446.0,-1572.0,0,2]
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
return {batch:2, placed:plan.length, missing, bad, rb};
