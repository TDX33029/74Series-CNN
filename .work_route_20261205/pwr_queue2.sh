#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
BOARDS="B04R_CONV1-9 B04R_CONV1-10 B04R_CONV1-6 B11-1_BUSFAB B11-2_BUSFAB B12-2_HOSTIO B03-2_MEMORY B03-5_MEMORY B03-6_MEMORY B03-7_MEMORY B01_SUPERVISOR B12-3_HOSTIO B03-8_MEMORY B13_LUT_REF B03-3_MEMORY B03-4_MEMORY B12-1_HOSTIO"
for b in $BOARDS; do
  echo "########## $b $(date +%H:%M:%S)"
  python work/power_finish.py "$b" --rounds 2 2>&1 | tail -30
done
echo "########## ALL DONE $(date +%H:%M:%S)"
