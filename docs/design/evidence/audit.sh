#!/bin/sh
# Full-engine scores, without and with the structured Gemma. Run by tools/audit.ps1.
cd /repo
T=/sandbox/linux-target/release
for set in heldout vision_corpus audit_corpus; do
  for mode in rules gemma; do
    extra=""
    [ $mode = gemma ] && extra="--llm-runtime http://jitmo-llm:8080 --llm-model /sandbox/models/gemma-structured-Q4_K_M.gguf"
    $T/jitmo-audit --worker $T/jitmo-model-worker --models /sandbox/models/minilm_tools \
      --corpus testset/$set.txt --md /sandbox/results/$set-$mode.md $extra > /sandbox/results/$set-$mode.log 2>&1
    echo "== $set $mode (exit $?)"
    head -3 /sandbox/results/$set-$mode.log
    tail -12 /sandbox/results/$set-$mode.log
  done
done
