const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : (r && r.list ? r.list : []);
const out = arr.map(c => ({ name: c.name, n: (c.list||[]).reduce((s,sub)=>s+(sub.list?sub.list.length:0),0), sample: (c.list||[]).slice(0,3) }));
return { doc: doc.uuid, rules: out };
