const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps) {
  const d=c.getState_Designator();
  if (!d.startsWith('U')) continue;
  out.push({ d, l:c.getState_Layer(), x:+c.getState_X().toFixed(2), y:+c.getState_Y().toFixed(2), r:c.getState_Rotation() });
}
const bad = out.filter(o=>o.l!==1);
return { n:out.length, chips:out, nonTopLayer:bad };
