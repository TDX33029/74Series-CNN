const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const by = {}; for (const c of comps) by[c.getState_Designator()] = c;
const out = {};
const probe = [['U5010',90],['U5011',90],['U5012',90],['U5014',90],['U5026',90],['U13001',90],['Q1',90],['R1',90],['LED_IN_DATA10',0],['RP1',90]];
let i = 0;
for (const [des, rot] of probe) {
  const c = by[des];
  if (!c) { out[des] = 'missing'; continue; }
  const px = 1000 + i * 800, py = -4000;
  const a = c.toAsync(); a.setState_X(px); a.setState_Y(py); a.setState_Rotation(rot); await a.done();
  const c2 = by[des];
  const pins = await c2.toAsync().getAllPins();
  out[des] = { rot: c2.getState_Rotation(), x: c2.getState_X(), y: c2.getState_Y(), fp: (c2.footprint&&c2.footprint.name)||'',
    pins: pins.map(p => ({ n: p.padNumber, ox: +(p.x - c2.getState_X()).toFixed(2), oy: +(p.y - c2.getState_Y()).toFixed(2), pad: p.pad, net: p.net })) };
  i++;
}
return out;
