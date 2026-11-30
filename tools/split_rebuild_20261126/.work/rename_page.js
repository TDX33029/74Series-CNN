const id='7b9bcb4e2a7bb4b7'; const nn='B05A-1_POOL1';
const r=await eda.dmt_Schematic.modifySchematicPageName(id,nn);
await new Promise(x=>setTimeout(x,800));
const info=await eda.dmt_Schematic.getSchematicPageInfo(id);
return JSON.stringify({r, name:info&&info.name});
