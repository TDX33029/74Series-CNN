const TARGET='8895b32d49c2124b';
await eda.dmt_Project.openProject('86c1d8c59be2462ebb49fab075a5c297');
await new Promise(r => setTimeout(r, 1200));
await eda.dmt_EditorControl.openDocument(TARGET);
await new Promise(r => setTimeout(r, 2500));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== TARGET) return JSON.stringify({__error:'ABORT wrong doc', target:TARGET, current:(doc&&doc.uuid)||null});

// board outline polygons
const outline=[];
for (const p of (await eda.pcb_PrimitivePolyline.getAll())) {
  let layer=null, poly=null;
  try { layer=p.getState_Layer(); } catch(e){}
  try { const s=p.getState_Polygon ? p.getState_Polygon() : null; poly = s && s.polygon ? s.polygon : (p.polygon||null); } catch(e){ poly=p.polygon||null; }
  outline.push({id:(p.getState_PrimitiveId?p.getState_PrimitiveId():null), layer, polygon:poly});
}

// all pads (pin-header / board bbox reference)
const allPads=(await eda.pcb_PrimitivePad.getAll()).map(p=>({
  x:Math.round(p.x*100)/100, y:Math.round(p.y*100)/100,
  pad:p.pad, net:p.net||'', layer:(p.getState_Layer?p.getState_Layer():null),
  num:p.padNumber
}));

// components with bbox + pin geometry
const comps=[];
for (const c of (await eda.pcb_PrimitiveComponent.getAll())) {
  const rec={des:c.getState_Designator(), x:Math.round(c.getState_X()*100)/100,
    y:Math.round(c.getState_Y()*100)/100, rot:c.getState_Rotation(),
    layer:c.getState_Layer(), fp:'', bbox:null, pins:[]};
  try { rec.fp=c.getState_Footprint().name; } catch(e){}
  try { const bb=await eda.pcb_Primitive.getPrimitivesBBox([c]); if(bb) rec.bbox={minX:+bb.minX.toFixed(2),minY:+bb.minY.toFixed(2),maxX:+bb.maxX.toFixed(2),maxY:+bb.maxY.toFixed(2)}; } catch(e){ rec.bboxErr=String(e); }
  try {
    const ps=await c.toAsync().getAllPins();
    rec.pins=(ps||[]).map(p=>({
      n:p.padNumber, padNumber:p.padNumber,
      x:Math.round(p.x*100)/100, y:Math.round(p.y*100)/100,
      pad:p.pad, net:p.net||'',
      rot:p.rotation, rotation:p.rotation
    }));
  } catch(e){ rec.pinErr=String(e); }
  comps.push(rec);
}
return JSON.stringify({doc:{uuid:doc.uuid,type:doc.documentType}, target:TARGET, outline,
  nPads:allPads.length, allPads, n:comps.length, comps});
