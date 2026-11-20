const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
let z=null;
try { z = await eda.dmt_EditorControl.zoomToAllPrimitives(); } catch(e) { z=String(e); }
await new Promise(r=>setTimeout(r,800));
const r = await eda.pcb_Drc.check(true,false,true);
const arr=Array.isArray(r)?r:[];
const cats=arr.map(c=>({name:c.name,n:(c.list||[]).reduce((s,g)=>s+(g.list?g.list.length:0),0)}));
const clr=arr.find(c=>(c.name||'').indexOf('Clearance')>=0);
const pairs=[];
for (const g of (clr&&clr.list)||[]) for (const e of (g.list||[])) pairs.push([e.obj1&&e.obj1.suffix, e.obj2&&e.obj2.suffix, e.errData&&e.errData.minDistance]);
return { zoom:z, cats, n:pairs.length, pairs: pairs.slice(0,40) };
