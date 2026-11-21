const info = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({edaConnected: true, current: info ? {uuid: info.uuid, type: info.documentType, name: info.name} : null});
