const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
const out = { docUuid: doc.uuid, docName: doc.name, docType: doc.documentType, ok: doc.uuid === TARGET };
const pads = await eda.pcb_PrimitivePad.getAll();
let bx = { xmin: 1e9, xmax: -1e9, ymin: 1e9, ymax: -1e9 };
for (const p of pads) { bx.xmin = Math.min(bx.xmin, p.x); bx.xmax = Math.max(bx.xmax, p.x); bx.ymin = Math.min(bx.ymin, p.y); bx.ymax = Math.max(bx.ymax, p.y); }
out.padCount = pads.length; out.padBBox = bx;
out.padsOutsideX0 = pads.filter(p => p.x < 0).length;
out.padsOutsideBoard = pads.filter(p => p.x < 0 || p.x > 3937.0079 || p.y > 0 || p.y < -3228.3465).length;
const comps = await eda.pcb_PrimitiveComponent.getAll();
out.compCount = comps.length;
out.compsOutsideBoard = comps.filter(c => c.getState_X() < 0 || c.getState_X() > 3937.0079 || c.getState_Y() > 0 || c.getState_Y() < -3228.3465).map(c => c.getState_Designator());
// all docs open?
try { out.docs = (await eda.dmt_EditorControl.getAllDocuments()).filter(d => d.documentType === 3).map(d => ({ name: d.name, uuid: d.uuid })); } catch (e) { out.docs = 'ERR ' + e.message; }
return out;
