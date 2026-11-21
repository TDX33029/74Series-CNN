const PROJ='86c1d8c59be2462ebb49fab075a5c297';
const TARGET='564310954c577de3';
let err=null, doc=null;
try{ await eda.dmt_Project.openProject(PROJ); }catch(e){ err='openProject:'+String(e); }
await new Promise(r=>setTimeout(r,800));
try{ await eda.dmt_EditorControl.openDocument(TARGET); }catch(e){ err=(err||'')+' openDocument:'+String(e); }
await new Promise(r=>setTimeout(r,1500));
try{ doc=await eda.dmt_SelectControl.getCurrentDocumentInfo(); }catch(e){ err=(err||'')+' docinfo:'+String(e); }
return JSON.stringify({expect:TARGET, current:(doc&&doc.uuid)||null, docType:(doc&&doc.documentType)||null, uuidMatch:!!(doc&&doc.uuid===TARGET), error:err});
