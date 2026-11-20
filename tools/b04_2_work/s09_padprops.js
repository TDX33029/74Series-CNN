const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k => k.getState_Designator() === 'U7049');
const a = c.toAsync();
const pins = await a.getAllPins();
const p = pins[0];
const props = {};
for (const k of Object.getOwnPropertyNames(Object.getPrototypeOf(p))) {
  if (k.startsWith('getState_') || k.startsWith('get')) {
    try { const v = p[k](); if (v === null || typeof v !== 'object' || Array.isArray(v)) props[k]=v; } catch(e){}
  }
}
// also plain fields
const plain={};
for (const k of Object.keys(p)) plain[k]=p[k];
return {props, plain, ownNames:Object.keys(p)};
