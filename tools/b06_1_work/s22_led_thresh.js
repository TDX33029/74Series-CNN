const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='LEDP1');
const before={x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation()};
const res={};
for (const x of [3847, 3847.6, 3848, 3848.5, 3849, 3849.5]) {
  let a=c.toAsync(); a.setState_X(x); a.setState_Y(-3000); a.setState_Rotation(0); await a.done();
  const r=await eda.pcb_Drc.check(true,false,true);
  const arr=Array.isArray(r)?r:[];
  const clr=arr.find(k=>(k.name||'').indexOf('Clearance')>=0);
  let outline=0;
  for (const g of (clr&&clr.list)||[]) for (const e of (g.list||[])) if ((e.errorObjType||'').indexOf('Outline')>=0) outline++;
  res[x]=outline;
}
let a=c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); a.setState_Rotation(before.r); await a.done();
return res;
