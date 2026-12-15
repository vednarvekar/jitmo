cd /repo
T=/sandbox/linux-target/release
for mode in rules gemma; do
  extra=""
  [ $mode = gemma ] && extra="--llm-runtime http://jitmo-llm:8080 --llm-model /sandbox/models/gemma-structured-Q4_K_M.gguf"
  $T/jitmo-audit --worker $T/jitmo-model-worker --models /sandbox/models/minilm_tools \
    --corpus /sandbox/tools/messy.txt --md /sandbox/results/messy-$mode.md $extra > /sandbox/results/messy-$mode.log 2>&1
  echo "$mode exit $?"
done
