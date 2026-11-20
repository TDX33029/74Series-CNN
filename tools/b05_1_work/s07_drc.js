const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const summary = arr.map(c => ({ name: c.name, n: (c.list || []).reduce((s, sub) => s + (sub.list ? sub.list.length : 0), 0) }));
const clr = arr.find(c => (c.name || '').toLowerCase().includes('clearance'));
let details = [];
if (clr) {
  for (const sub of (clr.list || [])) {
    for (const it of (sub.list || []).slice(0, 40)) {
      details.push({ title: it.title || it.name || '', obj1: it.obj1 || it.obj1Suffix || '', obj2: it.obj2 || it.obj2Suffix || '', minDistance: it.errData ? it.errData.minDistance : (it.minDistance || null), pos: it.position || null });
    }
  }
}
return { summary, clearanceCount: clr ? (clr.list || []).reduce((s, sub) => s + (sub.list ? sub.list.length : 0), 0) : 0, details: details.slice(0, 40) };
