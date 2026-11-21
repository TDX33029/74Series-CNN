
let r=null,e=null;
try{ r=await eda.pcb_Document.clearRouting('all'); }catch(x){ e=String(x); }
let lineCount=null,viaCount=null;
try{ const l=await eda.pcb_PrimitiveLine.getAll(); lineCount=l?l.length:null; }catch(x){}
try{ const v=await eda.pcb_PrimitiveVia.getAll(); viaCount=v?v.length:null; }catch(x){}
return JSON.stringify({clearResult:r,err:e,lineCount,viaCount});
