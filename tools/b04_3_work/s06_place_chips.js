const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const plan = [
 // c1 x=381.3  20p: 574A x2 + 273
 ['U7065',381.3,-50,90],['U7066',381.3,-1030,90],['U7112',381.3,-2010,90],
 // c2 x=929.7  28p ROM A pair
 ['U7081',929.7,-100,90],['U7082',929.7,-1480,90],
 // c3 x=1473.1 20p: 574B x2
 ['U7071',1473.1,-50,90],['U7072',1473.1,-1030,90],
 // c4 x=2011.5 28p ROM B pair
 ['U7083',2011.5,-100,90],['U7084',2011.5,-1480,90],
 // c5 x=2558.6 16p HC283
 ['U7103',2558.6,-50,90],['U7104',2558.6,-830,90],['U7089',2558.6,-1610,90],['U7090',2558.6,-2390,90],
 // c6 x=2938.6 16p HC283 + 157
 ['U7093',2938.6,-100,90],['U7094',2938.6,-880,90],['U7098',2938.6,-1660,90],['U7099',2938.6,-2440,90],
 // c7 x=3313.6 16p HC157 pairs
 ['U7068',3313.6,-50,90],['U7074',3313.6,-830,90],['U7069',3313.6,-1610,90],['U7075',3313.6,-2390,90],
 // bottom-left band, horizontal (rot=0)
 ['U7070',986.5,-2650,0],['U7076',1766.5,-2650,0],['U7073',986.5,-3020,0]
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
