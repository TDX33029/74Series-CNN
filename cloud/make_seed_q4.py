#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 fresh dump 生成云布线 seed（既有铜全部保护，只把残网标 failed）。

seed 语义（cloud/job/run_cloud.py）：
  * failed=false 的网 = 已有铜，作为障碍保留，不重布
  * failed=true  的网 = 只重布这些网（--only targets）

用法：
  python cloud/make_seed_q4.py            # 生成到 cloud/job/seeds_q4/
"""
import json
import os

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUT = os.path.join(ROOT, 'cloud/job/seeds_q4')
LAYERS = [1, 2, 15, 16, 17, 18]

# 残网名单（来源：B05-B10 用 12-07 真实 drc_sweep；老板用历次报告，写入后以本地 DRC 复核）
RESIDUAL = {
    'B01_SUPERVISOR': ['/B01_S01_SUPERVISOR/RESULT_VALID_CLEAR_N', 'DONE',
                       'ERROR', '/B01_S01_SUPERVISOR/TC4', '$1N2388'],
    'B03-2_MEMORY': ['ADDR6', 'ADDR7', 'FC2_ADDR2', 'FC2_ADDR3', 'FC2_ADDR5'],
    'B03-3_MEMORY': ['/B03_S04_MEMORIES/MEM_D6', '/B03_S04_MEMORIES/MEM_NOE_INT',
                     '/B03_S04_MEMORIES/NCS_LUT0_LO', 'DATA3', 'FC2_ADDR10'],
    'B04R_CONV1-2': ['AUTO_6N245', 'AUTO_2N2544', 'AUTO_2N2665', 'AUTO_2N2672',
                     'AUTO_2N2673', 'AUTO_2N2679', 'AUTO_2N2680', 'AUTO_2N2686',
                     'AUTO_2N2763', 'AUTO_2N2770', 'AUTO_2N2775', 'AUTO_2N2782',
                     'AUTO_2N2791', 'AUTO_2N2798', 'AUTO_2N2796', 'AUTO_2N2803',
                     'AUTO_2N2802', 'AUTO_2N2562', 'AUTO_2N2556', 'AUTO_3N9482',
                     'AUTO_3N9510', 'AUTO_2N2611', 'AUTO_6N248', 'AUTO_2N2807'],
    'B04R_CONV1-5': ['/B04_S07_CONV1/C1_A2_1', '/B04_S07_CONV1/C1_A2_2',
                     '/B04_S07_CONV1/C1_A2_5', '/B04_S07_CONV1/C1_A2_6',
                     '/B04_S07_CONV1/C1_B2_0', '/B04_S07_CONV1/C1_B2_3',
                     '/B04_S07_CONV1/C1_B2_5'],
    'B04R_CONV1-8': ['AUTO_2N2715_107195', 'AUTO_2N2729_D78E5F', 'AUTO_2N2686_DE0CB1',
                     'AUTO_2N2759', 'AUTO_2N2773', 'AUTO_2N2771_06BA83',
                     'AUTO_2N2778_FAC77E', 'AUTO_2N2799_85AB0B', 'AUTO_2N2674',
                     'AUTO_2N2722_E7F0FD', 'AUTO_2N2785_B262F0', 'AUTO_2N2792_625C2B'],
    'B06A_CONV2_b8': ['/B06_S08_CONV2/C2_OC_LAST_LO_N', '/B06_S08_CONV2/C2_OUT_BUF_N',
                      '/B06_S08_CONV2/C2_OX_PE_N', 'C2_ACC19', 'C2_ACC21'],
    'B08A_FC1_b5': ['/B08_S09_FC1/FC_BM5', '/B08_S09_FC1/FC_BM7', '/B08_S09_FC1/FC_BM9',
                    '/B08_S09_FC1/FC_SHIFT_EN', 'DATA0'],
    'B08A_FC1_b6': ['/B08_S17_FC1/FC_RQ_SAT0', 'DATA2', 'DATA3',
                    'FC1_ACC18', 'FC1_ACC19'],
    'B09A_FC2_b5': ['/B09_S09_FC2/FC_OUT_DATA5', '/B09_S09_FC2/FC_OUT_DATA6',
                    '/B09_S09_FC2/FC_PSUM8', '/B09_S09_FC2/FC_SUM0',
                    '/B09_S09_FC2/FC_SUM2', '/B09_S09_FC2/FC_SUM3',
                    '/B09_S09_FC2/FC_SUM4', '/B09_S09_FC2/FC_SUM6',
                    '/B09_S17_FC2/FC_RQ_B01_2', '/B09_S17_FC2/FC_RQ_BYTE3',
                    'FC2_ACC1', 'FC2_ACC6'],
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for b, res in RESIDUAL.items():
        dp = os.path.join(DUMPS, b + '.json')
        if not os.path.exists(dp):
            print('SKIP %-16s no dump' % b)
            continue
        dump = json.load(open(dp, encoding='utf-8'))
        co = dump.get('copper') or {}
        nets = {}

        def ent(n):
            return nets.setdefault(n, {'net': n, 'width': 10,
                                       'lines': [], 'vias': [], 'failed': False})

        for ln in co.get('lines') or []:
            net = (ln.get('net') or '').strip()
            lay = ln.get('layer')
            if not net or lay not in LAYERS:
                continue
            ent(net)['lines'].append({'Layer': LAYERS.index(lay),
                                      'X1': ln['startX'], 'Y1': ln['startY'],
                                      'X2': ln['endX'], 'Y2': ln['endY']})
        for v in co.get('vias') or []:
            net = (v.get('net') or '').strip()
            if net:
                ent(net)['vias'].append([v['x'], v['y']])

        # 残网：在铜里找不到同名网也要建条目（否则 --only 不会包含它）
        hit = 0
        for n in res:
            if n in nets:
                nets[n]['failed'] = True
                hit += 1
            else:
                ent(n)['failed'] = True
        out = list(nets.values())
        p = os.path.join(OUT, b + '.json')
        json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
        print('%-16s 网 %3d 线 %5d 孔 %4d 残网 %d(命中 %d) -> %s'
              % (b, len(out), sum(len(e['lines']) for e in out),
                 sum(len(e['vias']) for e in out), len(res), hit, os.path.basename(p)))


if __name__ == '__main__':
    main()
