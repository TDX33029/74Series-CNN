const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = [];
for (const c of comps) {
  const d = c.getState_Designator();
  if (!d.startsWith('LED') && !d.startsWith('Q') && !d.startsWith('R')) continue;
  out.push({ des: d, x: +c.getState_X().toFixed(2), y: +c.getState_Y().toFixed(2), rot: c.getState_Rotation(), layer: c.getState_Layer() });
}
return out;
