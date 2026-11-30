const id='9482b1341e5d5a16'; const nn='B05A-2_POOL1';
const r=await eda.dmt_Pcb.modifyPcbName(id,nn);
await new Promise(x=>setTimeout(x,800));
const info=await eda.dmt_Pcb.getPcbInfo(id);
return JSON.stringify({r, name:info&&info.name});
