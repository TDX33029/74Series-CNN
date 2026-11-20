const TARGET='57b3a17d097a9dc8';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out={};
for(const des of ['U7123','U14011','Q21002']){
  const c=comps.find(k=>k.getState_Designator()===des);
  const pins=await c.toAsync().getAllPins();
  const rec={des,rot:c.getState_Rotation(),pins:[]};
  for(const p of pins.slice(0,4)){
    const recp={n:p.padNumber,x:p.x,y:p.y,pad:p.pad,prot:p.rotation};
    try{ const bb=await eda.pcb_Primitive.getPrimitivesBBox([p]); recp.bb=bb; }catch(e){ recp.bberr=String(e); }
    rec.pins.push(recp);
  }
  out[des]=rec;
}
// pad primitives sample
try{
  const pads=await eda.pcb_PrimitivePad.getAll();
  out.nPads=pads.length;
  const s=pads[0];
  const names=[];
  let proto=Object.getPrototypeOf(s),lvl=0;
  while(proto&&lvl<2){for(const k of Object.getOwnPropertyNames(proto)){if(!k.startsWith('__'))names.push(k);}proto=Object.getPrototypeOf(proto);lvl++;}
  out.padMethods=names;
  out.padStates={};
  for(const m of ['getState_X','getState_Y','getState_Layer','getState_Pad','getState_Rotation','getState_PrimitiveId','getState_Net']){
    try{if(typeof s[m]==='function') out.padStates[m]=s[m]();}catch(e){out.padStates[m]='ERR '+e;}
  }
}catch(e){out.padAllErr=String(e);}
return JSON.stringify(out);
