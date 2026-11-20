const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : (r && r.list ? r.list : []);
const out = [];
for (const c of arr) {
  const items = [];
  for (const sub of (c.list || [])) for (const e of (sub.list || [])) {
    const ed = (e.explanation && e.explanation.errData) || {};
    items.push({ t: e.errorObjType, o1: (e.obj1 && e.obj1.suffix) || '', o2: (e.obj2 && e.obj2.suffix) || '',
      d: ed.minDistance, need: ed.clearance, p: ed.position || e.pos });
  }
  out.push({ name: c.name, n: items.length, items });
}
return out;
