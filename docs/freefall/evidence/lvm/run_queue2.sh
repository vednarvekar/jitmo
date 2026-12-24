#!/bin/sh
# second queue: 2B text-only tests, then 2B vision tests, then 0.8B Qwen3.5 with a JSON schema. One container at a time.
cd "$(dirname "$0")"
while ! grep -q TEXT08_DONE run_text1.log; do sleep 10; done
./run_text.sh qwen3vl_2b Qwen3VL-2B-Instruct-Q4_K_M.gguf --limit 200:10
./run_text.sh guiowl_2b  GUI-Owl-1.5-2B-Instruct.Q4_K_M.gguf --limit 200:10
./run_vlm.sh qwen3vl_2b Qwen3VL-2B-Instruct-Q4_K_M.gguf mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf --quality --qsize 1024x576 --qprompts norm --schema
./run_vlm.sh guiowl_2b  GUI-Owl-1.5-2B-Instruct.Q4_K_M.gguf GUI-Owl-1.5-2B-Instruct.mmproj-Q8_0.gguf --quality --qsize 1024x576 --qprompts norm --schema
./run_vlm.sh qwen35_08b Qwen3.5-0.8B-Q4_0.gguf mmproj-Qwen3.5-0.8B-Q8_0.gguf --nothink --no-speed --quality --qsize 1024x576 --qprompts norm --schema --tag _schema
echo QUEUE2_DONE
