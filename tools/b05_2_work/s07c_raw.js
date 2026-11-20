const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : (r && r.list ? r.list : []);
const c = arr.find(x => x.name === 'Clearance Error');
const sub = (c.list || [])[0];
const e = (sub.list || [])[0];
return { subName: sub.name, keys: Object.keys(e), json: JSON.stringify(e).slice(0, 2500) };
