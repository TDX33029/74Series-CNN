const TARGET = '1595c28f09776867';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT: wrong document ' + doc.uuid;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const us = comps.filter(c => String(c.getState_Designator()).startsWith('U'));
const out=[];
for (const c of us){
  const a=c.toAsync();
  const pins=await a.getAllPins();
  const X=c.getState_X(), Y=c.getState_Y();
  out.push({d:c.getState_Designator(),X,Y,rot:c.getState_Rotation(),
    pads:pins.map(p=>{
      const w=Array.isArray(p.pad)?p.pad[1]:0, h=Array.isArray(p.pad)?p.pad[2]:0;
      return {n:p.padNumber,
        dx:+(p.y-Y).toFixed(3), dy:+(X-p.x).toFixed(3),
        rx:+(Math.max(w,Array.isArray(p.pad)&&p.pad[0]==='RECT'&&p.pad.length>2?p.pad[2]:w)/2).toFixed(3),
        ry:+(h/2).toFixed(3), shape:p.pad, net:p.net};
    })});
}
return out;
