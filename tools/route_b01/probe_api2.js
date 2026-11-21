
const out={};
try{ const l=await eda.pcb_PrimitiveLine.getAll(); out.lineCount=l?l.length:null; }catch(e){out.lineErr=String(e);}
try{ out.autoRouting=eda.pcb_Document.autoRouting.toString().slice(0,500); }catch(e){out.autoRoutingErr=String(e);}
try{ out.check=eda.pcb_Drc.check.toString().slice(0,500); }catch(e){out.checkErr=String(e);}
try{ out.clearRouting=eda.pcb_Document.clearRouting.toString().slice(0,500); }catch(e){out.clearRoutingErr=String(e);}
return JSON.stringify(out);
