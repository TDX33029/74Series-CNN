const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const clr = arr.find(c => (c.name||'').indexOf('Clearance')>=0);
if (!clr) return { none: true, cats: arr.map(c=>c.name) };
const sub = clr.list || [];
const out=[];
for (const g of sub) {
  for (const e of (g.list||[])) {
    out.push(e);
  }
}
return { n: out.length, sample: out.slice(0,4), all: out.map(e=>({
  obj1: e.obj1, obj2: e.obj2,
  s1: e.obj1Suffix, s2: e.obj2Suffix,
  d: e.errData && (e.errData.minDistance!==undefined?e.errData.minDistance:e.errData),
  pos: e.errData && e.errData.position,
  rule: e.ruleName || e.name
})) };
