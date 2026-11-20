const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const groups = arr.map(c => ({name:c.name, n:(c.list||[]).reduce((s,sub)=>s+((sub.list||[]).length),0)}));
const errs=[];
for (const c of arr) {
  for (const sub of (c.list||[])) for (const e of (sub.list||[])) {
    errs.push({g:c.name, t:sub.name||'', o1:(e.obj1&&e.obj1.suffix)||'', o2:(e.obj2&&e.obj2.suffix)||'',
      p:e.position||null, md:e.errData&&e.errData.minDistance});
  }
}
return {groups, nErr:errs.length, sample:errs.filter(e=>e.g!=='Connection Error').slice(0,40),
  types: Object.entries(errs.reduce((a,e)=>{const k=e.g+'|'+e.t;a[k]=(a[k]||0)+1;return a;},{}))};
