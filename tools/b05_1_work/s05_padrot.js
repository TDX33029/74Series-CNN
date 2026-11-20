const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k => k.getState_Designator() === 'U5039');
const a = c.toAsync(); a.setState_X(2000); a.setState_Y(-2000); a.setState_Rotation(90); await a.done();
const c2 = comps.find(k => k.getState_Designator() === 'U5039');
const pins = await c2.toAsync().getAllPins();
const out = { pins: pins.slice(0, 4).map(p => ({ n: p.padNumber, ox: +(p.x - 2000).toFixed(2), oy: +(p.y + 2000).toFixed(2), pad: p.pad })) };
// find pad primitive for one of these
const padObjs = await eda.pcb_PrimitivePad.getAll();
const near = padObjs.filter(p => Math.abs(p.x - 2000) < 600 && Math.abs(p.y + 2000) < 500);
out.near = near.slice(0, 6).map(p => {
  const rec = { x: p.x, y: p.y };
  const keys = Object.keys(p).filter(k => k.startsWith('getState_'));
  rec.states = {};
  for (const k of keys) { try { rec.states[k.replace('getState_', '')] = p[k](); } catch (e) { rec.states[k] = 'ERR'; } }
  return rec;
});
return out;
