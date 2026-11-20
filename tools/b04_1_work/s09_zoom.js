const TARGET='57b3a17d097a9dc8';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return 'ABORT wrong doc '+doc.uuid;
const ok = await eda.pcb_Document.zoomToBoardOutline();
return JSON.stringify({ok});
