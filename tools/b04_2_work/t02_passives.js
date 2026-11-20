const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out = [];
for (const c of comps) {
  const des = String(c.getState_Designator());
  if (!/^(LED|Q|R)/.test(des)) continue;
  const pins = await c.toAsync().getAllPins();
  out.push({d: des, x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation(), l: c.getState_Layer(),
    pins: pins.map(p => ({n: String(p.padNumber), x: p.x, y: p.y, pad: p.pad, net: p.net}))});
}
return out;
