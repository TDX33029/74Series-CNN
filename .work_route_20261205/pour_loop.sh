#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
P=86c1d8c59be2462ebb49fab075a5c297
Q=f915e75a7ef6476a9362d994bfcd2727
run(){ echo "=== $(date +%H:%M:%S) $1"; timeout 400 python -u .work_b05r_route_20261202/pour_board.py "$2" ".work_route_20261205/pour_q4/$1" --project "$3" 2>&1 | tail -4; }
run B03-2_MEMORY 7f08bbdec72478d8 $P
run B03-5_MEMORY 42f9160329b94bb4 $P
run B03-6_MEMORY e4b2cb67c3463844 $P
run B03-7_MEMORY 046a237b7518687e $P
run B11-1_BUSFAB 5f343c18d39c83a3 $P
run B11-2_BUSFAB 2e26629e9e9ccc81 $P
run B12-2_HOSTIO 0a492c0aa955e7cc $P
run B12-3_HOSTIO 19fcdf94ef2e226b $P
run B04R_CONV1-1 e24a9142b0f38e03 $Q
run B04R_CONV1-3 6fe8357523c65649 $Q
run B04R_CONV1-4 76a12f9e9bce6469 $Q
run B04R_CONV1-6 9c7a15c5a39b6fee $Q
run B04R_CONV1-7 64bc482d19916713 $Q
run B04R_CONV1-9 7c0b6e54ace01c56 $Q
run B04R_CONV1-10 74a6e2263e1c025f $Q
run B04R_CONV1-11 59cd0b445c5584b0 $Q
echo "=== ALL DONE $(date +%H:%M:%S)"
