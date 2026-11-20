const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='LEDP1');
const before={x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation()};
let a=c.toAsync(); a.setState_X(3845); a.setState_Y(-459.34); a.setState_Rotation(0); await a.done();
const r = await eda.pcb_Drc.check(true,false,true);
const arr=Array.isArray(r)?r:[];
const cat=arr.find(k=>(k.name||'').indexOf('Clearance')>=0);
const out=[];
for (const g of (cat&&cat.list)||[]) for (const e of (g.list||[])) {
  const s1=e.obj1Suffix||'', s2=e.obj2Suffix||'';
  if (s1.indexOf('LEDP1')>=0 || s2.indexOf('LEDP1')>=0)
    out.push({t:e.errorObjType, s1,s2, d:e.errData&&e.errData.minDistance});
}
a=c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); a.setState_Rotation(before.r); await a.done();
return { n:out.length, errs: out.slice(0,10) };
