#!/bin/bash
# serial power pipeline for boards whose plan is final
set -u
BOARDS="$@"
for b in $BOARDS; do
  echo "===== $(date +%H:%M) $b"
  python work/power_board.py "$b" --iters 2
done
echo "===== batch done $(date +%H:%M)"
