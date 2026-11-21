const UUID='__UUID__';
let r={};
const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();
r.doc={uuid:doc&&doc.uuid, type:doc&&doc.documentType, name:doc&&doc.name};
if(!doc||doc.uuid!==UUID){ r.err='wrong-doc'; return JSON.stringify(r); }
// 层配置
try{
  const layers=await eda.pcb_Layer.getAllLayersInfo ? await eda.pcb_Layer.getAllLayersInfo() : null;
  r.layers_api='getAllLayersInfo';
  r.layers=layers;
}catch(e){ r.layers_err=String(e); }
// 现有走线数量
try{
  const tracks=await eda.pcb_PrimitiveLine.getAll ? await eda.pcb_PrimitiveLine.getAll() : null;
  r.existing_tracks=tracks?tracks.length:-1;
}catch(e){ r.tracks_err=String(e); }
// 现有过孔
try{
  const vias=await eda.pcb_PrimitiveVia.getAll ? await eda.pcb_PrimitiveVia.getAll() : null;
  r.existing_vias=vias?vias.length:-1;
}catch(e){ r.vias_err=String(e); }
// 元件数
try{
  const comps=await eda.pcb_PrimitiveComponent.getAll();
  r.comps=comps?comps.length:-1;
}catch(e){ r.comps_err=String(e); }
return JSON.stringify(r);
