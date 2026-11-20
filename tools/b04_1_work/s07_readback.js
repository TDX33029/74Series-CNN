const TARGET='57b3a17d097a9dc8';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const out=[];
for (const c of comps){
  const des=c.getState_Designator();
  const rec={des,layer:c.getState_Layer(),x:c.getState_X(),y:c.getState_Y(),rot:c.getState_Rotation()};
  if(!des.startsWith('J')){
    const pins=await c.toAsync().getAllPins();
    let xmin=1e9,xmax=-1e9,ymin=1e9,ymax=-1e9,pls={};
    for(const p of pins){xmin=Math.min(xmin,p.x);xmax=Math.max(xmax,p.x);ymin=Math.min(ymin,p.y);ymax=Math.max(ymax,p.y);pls[p.layer]=(pls[p.layer]||0)+1;}
    rec.padx=[xmin,xmax]; rec.pady=[ymin,ymax]; rec.padLayers=pls;
  }
  out.push(rec);
}
return JSON.stringify(out);
