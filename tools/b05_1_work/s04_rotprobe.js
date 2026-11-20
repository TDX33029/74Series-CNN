const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = {};
for (const [des, rot] of [['U5045', 90], ['Q20001', 90], ['R5019', 90], ['LED_ADC1', 0]]) {
  const c = comps.find(k => k.getState_Designator() === des);
  if (!c) { out[des] = 'missing'; continue; }
  const a = c.toAsync();
  a.setState_X(1000); a.setState_Y(-1000); a.setState_Rotation(rot);
  await a.done();
  const c2 = comps.find(k => k.getState_Designator() === des);
  const pins = await c2.toAsync().getAllPins();
  out[des] = {
    rot: c2.getState_Rotation(), x: c2.getState_X(), y: c2.getState_Y(),
    pins: pins.map(p => ({ n: p.padNumber, ox: +(p.x - c2.getState_X()).toFixed(2), oy: +(p.y - c2.getState_Y()).toFixed(2), pad: p.pad }))
  };
}
return out;
