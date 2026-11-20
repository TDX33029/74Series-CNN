const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 ['U7065',386.3,-500,90],
 ['U7066',386.3,-1480,90],
 ['U7112',386.3,-2460,90],
 ['U7081',951.1,-700,90],
 ['U7082',951.1,-2090,90],
 ['U7083',1666.2,-700,90],
 ['U7084',1666.2,-2090,90],
 ['U7071',2231.0,-500,90],
 ['U7072',2231.0,-1480,90],
 ['U7099',2231.0,-2360,90],
 ['U7103',2634.61,-405,90],
 ['U7104',2634.61,-1185,90],
 ['U7089',2634.61,-1965,90],
 ['U7090',2634.61,-2745,90],
 ['U7093',3024.76,-455,90],
 ['U7094',3024.76,-1235,90],
 ['U7068',3024.76,-2015,90],
 ['U7074',3024.76,-2795,90],
 ['U7069',3412.66,-405,90],
 ['U7075',3412.66,-1185,90],
 ['U7070',3412.66,-1965,90],
 ['U7076',3412.66,-2745,90],
 ['U7073',985.0,-2995.0,0],
 ['U7098',1765.0,-2995.0,0],
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[String(c.getState_Designator())] = c;
const missing=[];
for (const [des,x,y,r] of plan) {
  const c = byDes[des];
  if (!c) { missing.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(r); a.setState_Layer(1);
  await a.done();
}
const rb = plan.map(([des,x,y,r])=>{
  const c=byDes[des];
  return {d:des,x:+c.getState_X().toFixed(2),y:+c.getState_Y().toFixed(2),r:c.getState_Rotation(),l:c.getState_Layer()};
});
const bad = rb.filter(o=>{const p=plan.find(z=>z[0]===o.d); return Math.abs(p[1]-o.x)>0.5||Math.abs(p[2]-o.y)>0.5||p[3]!==o.r;});
return {placed:plan.length, missing, bad, rb};
