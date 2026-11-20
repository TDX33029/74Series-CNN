const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const out=[];
for (const c of arr) {
  if (c.name === 'Connection Error') continue;
  const subs = c.list || [];
  for (const sub of subs) {
    const items = sub.list || [];
    for (const e of items) {
      out.push({name:c.name, sub:sub.name, obj1:e.obj1, obj2:e.obj2, minDistance:e.minDistance, position:e.position, errData:e.errData ? {position:e.errData.position, minDistance:e.errData.minDistance} : null});
    }
  }
}
return {total:out.length, sample:out.slice(0,40)};
