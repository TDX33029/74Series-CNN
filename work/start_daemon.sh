#!/bin/bash
cd /d/Document/tempPrj/74Series-CNN
export MSYS_NO_PATHCONV=1
exec easyeda daemon start >> work/easyeda_daemon.log 2>&1
