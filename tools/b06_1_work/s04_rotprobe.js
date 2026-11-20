const TARGET = '1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k => k.getState_Designator() === 'U8187');
const before = { x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation() };
const read = async () => {
  const pins = await c.toAsync().getAllPins();
  return pins.map(p => ({ n: p.padNumber, x: +(+p.x).toFixed(3), y: +(+p.y).toFixed(3), pad: p.pad }));
};
const p0 = await read();
// move to safe open area first (x=2000,y=-1600) rot 0, then rot 90
let a = c.toAsync(); a.setState_X(2000); a.setState_Y(-1600); a.setState_Rotation(0); await a.done();
const pA = await read();
a = c.toAsync(); a.setState_Rotation(90); await a.done();
const pB = await read();
a = c.toAsync(); a.setState_Rotation(180); await a.done();
const pC = await read();
// restore
a = c.toAsync(); a.setState_X(before.x); a.setState_Y(before.y); a.setState_Rotation(before.r); await a.done();
const pR = await read();
return { before, p0, moved: pA, rot90: pB, rot180: pC, restored: { x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation() }, pR };
