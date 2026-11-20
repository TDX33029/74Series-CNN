const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const out=[];
for (const c of arr) {
  if (c.name === 'Connection Error') continue;
  for (const sub of (c.list||[])) for (const e of (sub.list||[])) {
    out.push([(e.obj1&&e.obj1.suffix)||'', (e.obj2&&e.obj2.suffix)||'', sub.name]);
  }
}
return {n:out.length, errs:out};
