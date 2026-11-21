
const t0=Date.now();
let result=null,err=null;
try{
  result=await eda.pcb_Document.autoRouting({
    RoutingNets:['$1N2143','$1N2146'],
    layers:[1,2,15,16],
    cornerStyle:0,
    optimization:1
  });
}catch(e){ err=String(e); }
let lineCount=null,lineErr=null;
try{ const l=await eda.pcb_PrimitiveLine.getAll(); lineCount=l?l.length:null; }catch(e){lineErr=String(e);}
return JSON.stringify({elapsedMs:Date.now()-t0, result, err, lineCount, lineErr});
