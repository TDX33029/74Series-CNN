const id='65990a1f5e3909e3'; const nn='B05A-1_POOL1_PCB';
const r=await eda.dmt_Pcb.modifyPcbName(id,nn);
await new Promise(x=>setTimeout(x,1000));
const info=await eda.dmt_Pcb.getPcbInfo(id);
return JSON.stringify({r, name:info&&info.name});
