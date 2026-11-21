
let tracks=null,vias=null,te=null,ve=null;
try{ tracks=await eda.pcb_PrimitiveTrack.getAll(); }catch(e){te=String(e);}
try{ vias=await eda.pcb_PrimitiveVia.getAll(); }catch(e){ve=String(e);}
return JSON.stringify({trackCount: tracks?tracks.length:null, trackErr:te, viaCount: vias?vias.length:null, viaErr:ve});
