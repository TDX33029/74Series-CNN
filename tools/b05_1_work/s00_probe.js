const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find(k => k.getState_Designator() === 'U5001') || comps[0];
let keys = [];
try { keys = Object.keys(c); } catch (e) {}
const gk = keys.filter(k => k.startsWith('getState_'));
const vals = {};
for (const k of gk) { try { vals[k] = c[k](); } catch (e) { vals[k] = 'ERR:' + e.message; } }
const ctor = c.constructor ? c.constructor.name : 'n/a';
return { des: c.getState_Designator(), ctor, keys, vals };
