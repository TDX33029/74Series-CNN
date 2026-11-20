const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const out={};
for (const c of arr) {
  if (c.name === 'Connection Error') continue;
  for (const sub of (c.list||[])) {
    if (!out[sub.name]) {
      const e=(sub.list||[])[0];
      out[sub.name] = e ? {explain:e.explanation, ruleName:e.ruleName, ruleTypeName:e.ruleTypeName} : null;
    }
  }
}
return out;
