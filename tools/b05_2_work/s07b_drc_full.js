const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : (r && r.list ? r.list : []);
const out = [];
for (const c of arr) {
  const items = [];
  for (const sub of (c.list || [])) for (const e of (sub.list || [])) items.push({
    t: e.errorObjType, o1: (e.errData && e.errData.obj1Suffix) || '', o2: (e.errData && e.errData.obj2Suffix) || '',
    d: e.errData ? +(e.errData.minDistance).toFixed(2) : null, need: e.errData ? +(e.errData.clearance).toFixed(3) : null,
    p: e.errData ? e.errData.position : null });
  out.push({ name: c.name, n: (c.list||[]).reduce((s,sub)=>s+(sub.list?sub.list.length:0),0), items });
}
return out;
