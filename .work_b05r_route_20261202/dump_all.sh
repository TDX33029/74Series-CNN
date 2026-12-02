#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
W=b016691a-7f73-4ed1-bf58-72d05e10ddb7
export MSYS_NO_PATHCONV=1
declare -A P=(
 [B06]=e454e80a3103434389e53635d4a89db0
 [B07]=78a055e2e4a14292a593ca57aec5a066
 [B08]=197637d5cdfa4d5cbfd230d61ead03b7
 [B09]=dd45b3642e5d47e3ac763f4cfff3b711
 [B10]=5e8116b7091c4a7cbbeb685238d0ff3b
)
for g in B06 B07 B08 B09 B10; do
  echo "######## $g ${P[$g]}"
  python -u .work_b05r_route_20261202/dump_project_boards.py $W ${P[$g]} .work_b05r_route_20261202/$g
done
echo ALLDONE
