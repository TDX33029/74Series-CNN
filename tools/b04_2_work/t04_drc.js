const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const groups = arr.map(c => ({name:c.name, n:(c.list||[]).reduce((s,sub)=>s+((sub.list||[]).length),0)}));
const errs=[];
for (const c of arr) {
  if (c.name === 'Connection Error') continue;
  for (const sub of (c.list||[])) for (const e of (sub.list||[])) {
    errs.push({t:sub.name, o1:(e.obj1&&e.obj1.suffix)||'', o2:(e.obj2&&e.obj2.suffix)||''});
  }
}
return {groups, nErr:errs.length, errs:errs.slice(0,200)};
