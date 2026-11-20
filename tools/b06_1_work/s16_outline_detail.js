const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true,false,true);
const arr = Array.isArray(r)?r:[];
const cat = arr.find(k=>(k.name||'').indexOf('Clearance')>=0);
const out={};
for (const g of (cat&&cat.list)||[]) {
  const t=g.name||'?';
  out[t]=out[t]||[];
  for (const e of (g.list||[])) out[t].push({o1:e.obj1Suffix,o2:e.obj2Suffix,d:e.errData&&e.errData.minDistance,pos:e.errData&&e.errData.position});
}
return out;
