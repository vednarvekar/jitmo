#!/bin/sh
# usage: run_vlm.sh <name> <model.gguf> <mmproj.gguf> [bench_vlm.py args...]   (one container at a time; 2 CPUs, 6 GB)
name=$1; model=$2; mm=$3; shift 3
MSYS_NO_PATHCONV=1 docker run --rm --name "lvm-$name" --cpus 2 --memory 6g \
  -v 'V:\Code\Jitmo-sandbox\lvm-models:/models:ro' \
  -v "$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd):/ev" \
  lvm-bench python -I /ev/bench_vlm.py --name "$name" --model "/models/$model" --mmproj "/models/$mm" \
  --tasks /ev/tasks --out /ev/results "$@"
