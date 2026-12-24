#!/bin/sh
# usage: run_text.sh <name> <model.gguf> [bench_text.py args]  (one container at a time; 2 CPUs, 6 GB, no mmproj)
name=$1; model=$2; shift 2
MSYS_NO_PATHCONV=1 docker run --rm --name "lvm-t-$name" --cpus 2 --memory 6g \
  -v 'V:\Code\Jitmo-sandbox\lvm-models:/models:ro' -v "$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd):/ev" \
  lvm-bench python -I /ev/bench_text.py --name "$name" --model "/models/$model" "$@"
