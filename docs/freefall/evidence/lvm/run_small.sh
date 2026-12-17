#!/bin/sh
# runs the small vision models one after another (never two at once); quality at 1024x576
cd "$(dirname "$0")"
Q="--quality --qsize 1024x576"
./run_vlm.sh qwen35_08b  Qwen3.5-0.8B-Q4_0.gguf             mmproj-Qwen3.5-0.8B-Q8_0.gguf        --nothink $Q
./run_vlm.sh holo31_08b  Holo-3.1-0.8B.Q4_K_M.gguf          Holo-3.1-0.8B.mmproj-Q8_0.gguf       --nothink $Q
./run_vlm.sh smolvlm500m SmolVLM-500M-Instruct-Q8_0.gguf    mmproj-SmolVLM-500M-Instruct-Q8_0.gguf $Q
./run_vlm.sh smolvlm256m SmolVLM-256M-Instruct-Q8_0.gguf    mmproj-SmolVLM-256M-Instruct-Q8_0.gguf $Q
echo ALL_SMALL_DONE
