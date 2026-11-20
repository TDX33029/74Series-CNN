const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='LEDP1');
const before={x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation()};
const results={};
for (const [tag,x,y] of [['x3850',3850,-3000],['x3862',3862,-3000],['x3900',3900,-3000]]) {
  let a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(0); await a.done();
  const r = await eda.pcb_Drc.check(true,false,true);
  const arr = Array.isArray(r)?r:[];
  const cat = arr.find(k=>(k.name||'').indexOf('Clearance')>=0);
  const types={}; const samples=[];
  for (const g of (cat&&cat.list)||[]) for (const e of (g.list||[])) {
    const t=e.errorObjType||'?'; types[t]=(types[t]||0)+1;
    if ((e.obj1Suffix||'').indexOf('LEDP1')>=0||(e.obj2Suffix||'').indexOf('LEDP1')>=0) samples.push({t,o1:e.obj1Suffix,o2:e.obj2Suffix});
  }
  results[tag]={types,samples};
}
let a=c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); a.setState_Rotation(before.r); await a.done();
return results;
