#!/usr/bin/env bash
# MAIN run chain (s273): phase 1 gpt-oss full grid, then phase 2 qwen A+C.
# Phase 3 (qwen B x 10 contested controls) is launched separately after
# phase 1 results select the contested set.
set -u
cd /opt/data/workspace/scratch/s270_apart

timeout 14400 python3 pipeline.py --run-id MAIN --models gpt-oss-120b --passes A,B,C --repeats 3 > main_gpt.log 2>&1
echo "PHASE1-EXIT=$?" >> main_chain.log

timeout 93600 python3 pipeline.py --run-id MAIN --models qwen3.8-27b --passes A,C --repeats 1 > main_qwen_ac.log 2>&1
echo "PHASE2-EXIT=$?" >> main_chain.log

echo "MAIN-CHAIN-DONE" >> main_chain.log
