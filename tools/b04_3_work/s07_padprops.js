const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes={}; for (const c of comps) byDes[String(c.getState_Designator())]=c;
const c = byDes['U7065'];
const pins = await c.toAsync().getAllPins();
const p0 = pins[0];
const keys = [];
for (const k in p0) { try { keys.push([k, typeof p0[k], (typeof p0[k]==='object'&&p0[k]!==null)?JSON.stringify(p0[k]):String(p0[k])]); } catch(e){} }
// also try getState_* methods on pad
const methods = [];
for (const k in p0) { if (typeof p0[k]==='function') methods.push(k); }
let bbox=null, bboxErr=null;
try { bbox = await eda.pcb_Primitive.getPrimitivesBBox([p0]); } catch(e) { bboxErr=String(e); }
return {comp:{x:c.getState_X(),y:c.getState_Y(),r:c.getState_Rotation()}, pad0:{x:p0.x,y:p0.y,pad:p0.pad,net:p0.net}, keys, methods, bbox, bboxErr};
