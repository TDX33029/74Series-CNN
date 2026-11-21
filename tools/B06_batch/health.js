let info=null, err=null;
try{ info=await eda.dmt_SelectControl.getCurrentDocumentInfo(); }catch(e){ err=String(e); }
return JSON.stringify({edaConnected:(err===null && !!info), info: info?{uuid:info.uuid, type:info.documentType, name:info.name}:null, error:err});
