const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const out = arr.map(c => ({ name: c.name, n: (c.list||[]).reduce((s,sub)=>s+(sub.list?sub.list.length:0),0) }));
return { cats: out };
