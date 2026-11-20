const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const out=[];
for (const c of arr) {
  if (c.name === 'Connection Error') continue;
  for (const sub of (c.list||[])) for (const e of (sub.list||[])) {
    out.push({t:sub.name, o1:(e.obj1&&e.obj1.suffix)||'', o2:(e.obj2&&e.obj2.suffix)||'',
      md:e.minDistance, ed:e.errData, exp:(e.explain&&e.explain.param)||null});
  }
}
return {n:out.length, sample:out.slice(0,6), all:out.map(o=>({o1:o.o1,o2:o.o2,md:o.ed&&o.ed.minDistance,cl:o.ed&&o.ed.clearance,exp:o.exp}))};
