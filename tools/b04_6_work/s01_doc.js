const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
const boards = await eda.dmt_Board.getAllBoardsInfo();
return JSON.stringify({doc, boards});
