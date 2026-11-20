const TARGET = '1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = {};
for (const des of ['U8144', 'U8066']) {
  const c = comps.find(k => k.getState_Designator() === des);
  const before = { x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation() };
  let a = c.toAsync(); a.setState_Rotation(90); await a.done();
  const pins = await c.toAsync().getAllPins();
  out[des] = { before, pins: pins.map(p => ({ n: p.padNumber, x: +(+p.x).toFixed(2), y: +(+p.y).toFixed(2), pad: p.pad })) };
  a = c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); a.setState_Rotation(before.r); await a.done();
  out[des].restored = { x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation() };
}
return out;
