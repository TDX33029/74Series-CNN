#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
python -u .work_b04r_all_20261202/finalize.py 3 .work_b04r_all_20261202/b3_delta.json >> .work_b04r_all_20261202/chain.log 2>&1
for i in 6 7 9 11; do
  python -u .work_b04r_all_20261202/finalize.py $i >> .work_b04r_all_20261202/chain.log 2>&1
done
python -u .work_b04r_all_20261202/chunk_apply.py 2 8 >> .work_b04r_all_20261202/chain.log 2>&1
python -u .work_b04r_all_20261202/finalize.py 2 >> .work_b04r_all_20261202/chain.log 2>&1
python -u .work_b04r_all_20261202/finalize.py 8 >> .work_b04r_all_20261202/chain.log 2>&1
echo CHAIN_DONE >> .work_b04r_all_20261202/chain.log
