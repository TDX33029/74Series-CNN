const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 ['Q21023',3412.66,-1451.0,90,2],
 ['R31041',3379.0,-1451.0,0,2],
 ['R31040',3446.0,-1451.0,0,2],
 ['Q21024',3412.66,-1330.0,90,2],
 ['R31043',3379.0,-1330.0,0,2],
 ['R31042',3446.0,-1330.0,0,2],
 ['Q21025',3412.66,-1209.0,90,2],
 ['R31045',3379.0,-1209.0,0,2],
 ['R31044',3446.0,-1209.0,0,2],
 ['Q21026',3412.66,-1088.0,90,2],
 ['R31047',3379.0,-1088.0,0,2],
 ['R31046',3446.0,-1088.0,0,2],
 ['Q21027',3412.66,-967.0,90,2],
 ['R31049',3379.0,-967.0,0,2],
 ['R31048',3446.0,-967.0,0,2],
 ['Q21028',3412.66,-846.0,90,2],
 ['R31051',3379.0,-846.0,0,2],
 ['R31050',3446.0,-846.0,0,2],
 ['Q21029',3412.66,-725.0,90,2],
 ['R31053',3379.0,-725.0,0,2],
 ['R31052',3446.0,-725.0,0,2],
 ['Q21030',3412.66,-604.0,90,2],
 ['R31055',3379.0,-604.0,0,2],
 ['R31054',3446.0,-604.0,0,2],
 ['Q21018',3412.66,-450,90,2],
 ['RP1',3412.66,-3146,0,2]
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
return {batch:3, placed:plan.length, missing, bad, rb};
