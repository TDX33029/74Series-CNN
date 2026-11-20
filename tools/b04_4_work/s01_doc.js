const d = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({uuid:d.uuid, type:d.documentType, name:d.name, tabId:d.tabId});
