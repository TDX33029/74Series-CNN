
const names=['pcb_PrimitiveTrack','pcb_PrimitiveWire','pcb_PrimitiveLine','pcb_PrimitiveRoute','pcb_PrimitiveVia','pcb_PrimitivePad','pcb_PrimitiveComponent','pcb_Document','pcb_Layer','pcb_Drc'];
const out={};
for(const n of names){
  const o=eda[n];
  if(!o){ out[n]='UNDEF'; continue; }
  const fs=[];
  try{ for(const k of Object.keys(o)) fs.push(k); }catch(e){}
  out[n]=fs;
}
return JSON.stringify(out);
