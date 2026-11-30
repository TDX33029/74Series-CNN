const id='892e01174d36fd7a'; const nn='B05A-1_POOL1';
const r=await eda.dmt_Schematic.modifySchematicName(id,nn);
await new Promise(x=>setTimeout(x,800));
const info=await eda.dmt_Schematic.getSchematicInfo(id);
return JSON.stringify({r, name:info&&info.name});
