const TARGET='8895b32d49c2124b';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== TARGET) return JSON.stringify({__error:'wrong doc', cur:(doc&&doc.uuid)||null});
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const out = [];
for (const cat of arr) {
  const subs = [];
  for (const s of (cat.list||[])) {
    const items = [];
    for (const it of (s.list||[]).slice(0,10)) {
      items.push({obj1:it.obj1, obj2:it.obj2, objs:it.objs, explanation:it.explanation,
                  errorType:it.errorType, errorObjType:it.errorObjType, ruleName:it.ruleName});
    }
    subs.push({sub:s.name, n:(s.list||[]).length, items:items});
  }
  out.push({name:cat.name, subs:subs});
}
return JSON.stringify(out);
