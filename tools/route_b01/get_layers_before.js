
const layers = await eda.pcb_Layer.getAllLayers();
const arr = (layers||[]).map(l=>{
  let o={};
  for (const k of ['layerId','id','name','layerName','type','layerType','status','layerStatus','isEnabled','enabled','color','isTop','isBottom']) {
    try { if (l[k]!==undefined) o[k]=l[k]; } catch(e){}
  }
  // try getters
  for (const g of ['getLayerId','getId','getName','getLayerName','getType','getLayerType','getStatus','getLayerStatus','getIsEnabled']) {
    try { if (typeof l[g]==='function') o[g]=l[g](); } catch(e){}
  }
  return o;
});
return JSON.stringify({count:(layers||[]).length, layers:arr});
