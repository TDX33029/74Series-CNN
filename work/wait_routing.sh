#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN || exit 1
while true; do
  n=$(ls .work_route_20261205/out/*/plan_final.json 2>/dev/null | wc -l)
  p=$(ps -W 2>/dev/null | grep -ci "python" )
  echo "$(date +%H:%M:%S) plans=$n"
  if [ "$n" -ge 46 ]; then break; fi
  if ! grep -q ROUTEDONE .work_route_20261205/route_all3.log 2>/dev/null; then :; else break; fi
  sleep 60
done
echo "WAIT_DONE plans=$(ls .work_route_20261205/out/*/plan_final.json | wc -l)"
