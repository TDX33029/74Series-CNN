#!/usr/bin/env python3
"""打开指定 uuid 的 PCB 文档并确认当前文档匹配（阶段3应用前准备）。
用法: python -I tools/B04_batch/_eda_open.py <uuid>
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/
from bridge_run import run  # noqa: E402

PROJECT = '86c1d8c59be2462ebb49fab075a5c297'

def main():
    uuid = sys.argv[1]
    js = f"""
await eda.dmt_Project.openProject('{PROJECT}');
await new Promise(r => setTimeout(r, 700));
await eda.dmt_EditorControl.openDocument('{uuid}');
await new Promise(r => setTimeout(r, 1500));
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return JSON.stringify({{ok: !!doc && doc.uuid === '{uuid}', uuid:(doc&&doc.uuid)||null, type:(doc&&doc.documentType)||null}});
"""
    res, err = run(js, timeout=90)
    if err:
        print('ERROR:', err); sys.exit(1)
    print(res)
    d = json.loads(res)
    if not d.get('ok'):
        print(f'OPEN FAIL: target={uuid} current={d.get("uuid")}'); sys.exit(2)

if __name__ == '__main__':
    main()
