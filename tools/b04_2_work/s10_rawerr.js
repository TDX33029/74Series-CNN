const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
for (const c of arr) {
  if (c.name === 'Connection Error') continue;
  const sub = (c.list||[])[0];
  const e = sub ? (sub.list||[])[0] : null;
  return {catKeys:Object.keys(c), subKeys:sub?Object.keys(sub):null, errKeys:e?Object.keys(e):null, err:e, cat:c.name, subName:sub?sub.name:null};
}
return 'no clearance';
