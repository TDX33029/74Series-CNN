#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
python -u .work_b04r_all_20261202/chunk_apply.py 4 5 >> .work_b04r_all_20261202/chain.log 2>&1
python -u .work_b04r_all_20261202/finalize.py 4 >> .work_b04r_all_20261202/chain.log 2>&1
python -u .work_b04r_all_20261202/finalize.py 5 >> .work_b04r_all_20261202/chain.log 2>&1
echo CHAIN2_DONE >> .work_b04r_all_20261202/chain.log
