const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
for (const c of arr) {
  if (c.name === 'Connection Error') continue;
  for (const sub of (c.list||[])) {
    for (const e of (sub.list||[])) {
      return {keys:Object.keys(e), e:e, explain:e.explain, subName:sub.name};
    }
  }
}
return 'none';
