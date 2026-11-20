const TARGET = '63e51bbf27830514';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid + ' type=' + doc.documentType;
const out = { doc: { uuid: doc.uuid, type: doc.documentType, name: doc.name } };
// board frame
const pls = await eda.pcb_PrimitivePolyline.getAll();
out.polylines = pls.map(p => ({ id: p.getState_PrimitiveId(), layer: p.getState_Layer(), polygon: p.polygon }));
// components
const comps = await eda.pcb_PrimitiveComponent.getAll();
out.compCount = comps.length;
out.comps = comps.map(c => ({ d: c.getState_Designator(), n: c.getState_Name(), x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation(), l: c.getState_Layer() }));
// class counts
const cls = {};
for (const o of out.comps) { const k = String(o.d).replace(/[0-9].*$/, ''); cls[k] = (cls[k] || 0) + 1; }
out.cls = cls;
// pads bbox
const pads = await eda.pcb_PrimitivePad.getAll();
out.padCount = pads.length;
let ax=1e9,bx=-1e9,ay=1e9,by=-1e9;
for (const p of pads) { ax=Math.min(ax,p.x); bx=Math.max(bx,p.x); ay=Math.min(ay,p.y); by=Math.max(by,p.y); }
out.allPadBBox = {x0:ax,x1:bx,y0:ay,y1:by};
// header J pads
const hdr = pads.filter(p => p.net && String(p.net).indexOf('J') >= 0);
let hx0=1e9,hx1=-1e9,hy0=1e9,hy1=-1e9;
for (const p of hdr) { hx0=Math.min(hx0,p.x); hx1=Math.max(hx1,p.x); hy0=Math.min(hy0,p.y); hy1=Math.max(hy1,p.y); }
out.headerBBox = {n:hdr.length, x0:hx0,x1:hx1,y0:hy0,y1:hy1};
out.headerSample = hdr.slice(0,5).map(p=>({x:p.x,y:p.y,net:p.net,num:p.padNumber,pad:p.pad}));
return out;
