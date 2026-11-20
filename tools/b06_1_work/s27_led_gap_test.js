const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='LEDP1');
const before={x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation()};
const res={};
for (const [tag,x,y] of [['3845@-459',3845,-459.34],['3845@-3150',3845,-3150],['3847.6@-459',3847.6,-459.34],['3849@-459',3849,-459.34]]) {
  let a=c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(0); await a.done();
  const r=await eda.pcb_Drc.check(true,false,true);
  const arr=Array.isArray(r)?r:[];
  const clr=arr.find(k=>(k.name||'').indexOf('Clearance')>=0);
  const errs=[];
  for (const g of (clr&&clr.list)||[]) for (const e of (g.list||[])) { const s=JSON.stringify(e.obj1)+JSON.stringify(e.obj2); if (s.indexOf('LEDP1')>=0) errs.push({t:e.errorObjType,d:e.errData&&e.errData.minDistance}); }
  res[tag]=errs;
}
let a=c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); a.setState_Rotation(before.r); await a.done();
return res;
