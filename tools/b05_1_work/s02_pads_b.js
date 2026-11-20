const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = [];
for (let i = 80; i < Math.min(158, comps.length); i++) {
  const c = comps[i];
  const rec = { d: c.getState_Designator(), fp: (c.footprint && c.footprint.name) || '', l: c.getState_Layer(), x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation(), pins: null };
  try {
    const pins = await c.toAsync().getAllPins();
    rec.pins = (pins || []).map(p => ({ n: p.padNumber, x: p.x, y: p.y, pad: p.pad, net: p.net, l: p.layer }));
  } catch (e) { rec.pinErr = String(e); }
  out.push(rec);
}
return { start: 80, n: out.length, total: comps.length, comps: out };