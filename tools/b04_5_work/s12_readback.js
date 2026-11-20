const TARGET='4f27caeb9456f979';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  const des=c.getState_Designator();
  if (des.startsWith('U')||des.startsWith('J')) continue;
  const rec={des, x:Math.round(c.getState_X()*1000)/1000, y:Math.round(c.getState_Y()*1000)/1000,
    rot:c.getState_Rotation(), layer:c.getState_Layer()};
  try{ const pins=await c.toAsync().getAllPins();
    rec.pins=(pins||[]).map(p=>({n:p.padNumber,x:Math.round(p.x*1000)/1000,y:Math.round(p.y*1000)/1000,pad:p.pad,layer:p.layer,prot:p.rotation}));
  }catch(e){ rec.err=String(e); }
  out.push(rec);
}
return JSON.stringify(out);
