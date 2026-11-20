const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='U8091');
const before={x:c.getState_X(),y:c.getState_Y()};
const res={};
for (const dx of [-10, -20, -40, -100]) {
  let a=c.toAsync(); a.setState_X(before.x+dx); await a.done();
  const r=await eda.pcb_Drc.check(true,false,true);
  const arr=Array.isArray(r)?r:[];
  const clr=arr.find(k=>(k.name||'').indexOf('Clearance')>=0);
  let n=0, related=0;
  for (const g of (clr&&clr.list)||[]) for (const e of (g.list||[])) { n++; const s=(e.obj1&&e.obj1.suffix||'')+(e.obj2&&e.obj2.suffix||''); if (s.indexOf('U8091')>=0) related++; }
  res[dx]={n,related};
}
let a=c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); await a.done();
return { before, res };
