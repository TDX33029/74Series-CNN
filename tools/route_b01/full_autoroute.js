
const t0=Date.now();
let result=null,err=null;
try{
  result=await eda.pcb_Document.autoRouting({
    layers:[1,2,15,16],
    cornerStyle:0,
    optimization:1
  });
}catch(e){ err=String(e); }
return JSON.stringify({elapsedMs:Date.now()-t0, result, err});
