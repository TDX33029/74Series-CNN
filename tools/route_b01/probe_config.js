
const out={};
try{ out.f=eda.pcb_Document.getAutoRoutingUserConfig.toString(); }catch(e){out.err=String(e);}
return JSON.stringify(out);
