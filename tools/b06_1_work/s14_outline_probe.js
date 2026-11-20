const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k=>k.getState_Designator()==='LEDP1');
const before={x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation()};
let a=c.toAsync(); a.setState_X(3850); a.setState_Y(-3000); a.setState_Rotation(0); await a.done();
const r = await eda.pcb_Drc.check(true,false,true);
const arr = Array.isArray(r)?r:[];
const cats = arr.map(c=>({name:c.name,n:(c.list||[]).reduce((s,sub)=>s+(sub.list?sub.list.length:0),0)}));
const outline=[];
for (const cat of arr) {
  if ((cat.name||'').toLowerCase().indexOf('outline')<0 && (cat.name||'').indexOf('板框')<0) continue;
  for (const g of (cat.list||[])) for (const e of (g.list||[])) outline.push(e.obj1Suffix||e.obj2Suffix||e.explanation);
}
a=c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); a.setState_Rotation(before.r); await a.done();
return { cats, outlineErrors: outline };
