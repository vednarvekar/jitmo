#!/bin/sh
# Full-engine run on five request sets, rules+MiniLM and with the structured Gemma.
# Copied from V:\Code\Jitmo-sandbox\tools\audit.sh (the original is untouched).
# Runs INSIDE the jitmo-rust container: repo at /repo (ro), sandbox at /sandbox.
# Gemma runs as a second container (name design-llm) reachable as http://design-llm:8080.
cd /repo
T=/sandbox/linux-target-design/release
OUT=/sandbox/design/results
mkdir -p $OUT
run() {  # name corpus-path mode
  extra=""
  [ "$3" = gemma ] && extra="--llm-runtime http://design-llm:8080 --llm-model /sandbox/models/gemma-structured-Q4_K_M.gguf"
  $T/jitmo-audit --worker $T/jitmo-model-worker --models /sandbox/models/minilm_tools \
    --corpus "$2" --md $OUT/$1-$3.md $extra > $OUT/$1-$3.log 2>&1
  echo "== $1 $3 (exit $?)  $(grep -c '| pass' $OUT/$1-$3.md) pass"
}
for set in heldout vision_corpus audit_corpus messy_typo; do
  for mode in rules gemma; do run $set testset/$set.txt $mode; done
done
for mode in rules gemma; do run e2e /sandbox/design/sets/e2e.txt $mode; done
