#!/usr/bin/env python3
"""导出指定 PCB 的完整状态数据包（泛化版，uuid 为参数）。

用法: python tools/layout_tools/export_board.py <uuid> <out.json>
产出: {doc, outline, allPads, comps[des/x/y/rot/layer/fp/bbox/pins]}
"""
import json,sys,os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bridge_run import run

TPL=os.path.join(os.path.dirname(os.path.abspath(__file__)),'export_current.js')

def main():
    uuid,outf=sys.argv[1],sys.argv[2]
    js=open(TPL,encoding='utf-8').read().replace('__UUID__',uuid)
    res,err=run(js,timeout=120)
    if err:print('ERROR:',err);sys.exit(1)
    data=json.loads(res)
    if isinstance(data,dict) and data.get('__error'):
        print('ERROR:',data);sys.exit(2)
    json.dump(data,open(outf,'w',encoding='utf-8'),ensure_ascii=False)
    n=len(data['comps']);np=sum(len(c['pins']) for c in data['comps'])
    print(f'OK {outf}: comps={n} pads={np} outline={len(data["outline"])}')

if __name__=='__main__':main()
