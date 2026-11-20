const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const us = comps.filter(c => String(c.getState_Designator()).startsWith('U'));
const out = [];
for (const c of us) {
  const des = c.getState_Designator();
  const a = c.toAsync();
  let pins = null;
  try { pins = await a.getAllPins(); } catch(e) { pins = null; }
  const rec = { d: des, x: c.getState_X(), y: c.getState_Y(), r: c.getState_Rotation(), l: c.getState_Layer(), nPins: pins ? pins.length : -1 };
  if (pins && pins.length) {
    let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
    const shapes = {};
    for (const p of pins) {
      x0=Math.min(x0,p.x); x1=Math.max(x1,p.x); y0=Math.min(y0,p.y); y1=Math.max(y1,p.y);
      const s = JSON.stringify(p.pad || p.padShape || null);
      shapes[s]=(shapes[s]||0)+1;
    }
    rec.pinBBox = {x0,x1,y0,y1};
    rec.halfSpan = {hx: Math.max(Math.abs(x0-rec.x? rec.x: c.getState_X()),0), dummy:0};
    rec.shapes = shapes;
    rec.sample = pins.slice(0,3).map(p=>({num:p.padNumber,x:p.x,y:p.y,pad:p.pad,net:p.net}));
  }
  // bbox
  try {
    const bb = await eda.pcb_Primitive.getPrimitivesBBox([c]);
    rec.bbox = bb;
  } catch(e) { rec.bboxErr = String(e); }
  out.push(rec);
}
return out;
