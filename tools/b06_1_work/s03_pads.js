const TARGET = '1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = [];
for (const c of comps) {
  const rec = { d: c.getState_Designator(), fp: (c.footprint && c.footprint.name) || '', l: c.getState_Layer(), x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation(), pins: null };
  try {
    const pins = await c.toAsync().getAllPins();
    rec.pins = (pins || []).map(p => ({ n: p.padNumber, x: +(+p.x).toFixed(3), y: +(+p.y).toFixed(3), pad: p.pad, net: p.net, l: p.layer }));
  } catch (e) { rec.pinErr = String(e); }
  out.push(rec);
}
return { n: out.length, comps: out };
