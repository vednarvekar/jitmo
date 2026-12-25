#!/bin/sh
# third queue: speech to text, then speed levers (cache, image size, threads), then SmolVLM. One container at a time.
cd "$(dirname "$0")"
while ! grep -q QUEUE2_DONE run_queue2.log; do sleep 10; done
D='V:\Code\Jitmo-sandbox\lvm-models'
STT() { MSYS_NO_PATHCONV=1 docker run --rm --name lvm-stt --cpus 2 --memory 6g -v "$D:/models:ro" -v "$(pwd -W):/ev" -e HF_HOME=/tmp/hf lvm-bench python -I /ev/bench_stt.py --wav /ev/jfk10.wav --out /ev/results "$@"; }
MSYS_NO_PATHCONV=1 docker run --rm --name lvm-clip -v "$(pwd -W):/ev" lvm-bench python -I -c "
import wave
w=wave.open('/opt/whisper.cpp/samples/jfk.wav'); n=w.getframerate()*10; d=w.readframes(n); p=w.getparams(); w.close()
o=wave.open('/ev/jfk10.wav','wb'); o.setparams(p); o.writeframes(d); o.close(); print(p)"
for m in tiny.en-q5_1 tiny.en base.en-q5_1 base.en small.en-q5_1 small.en; do STT --engine whisper:/models/ggml-$m.bin; done
STT --engine moonshine:tiny
STT --engine moonshine:base
STT --engine parakeet-int8
STT --engine vosk-small
# speed levers on Holo-3.1-0.8B (GUI-trained, best 0.8B): smaller images, cache, 1 thread
./run_vlm.sh holo31_08b_small Holo-3.1-0.8B.Q4_K_M.gguf Holo-3.1-0.8B.mmproj-Q8_0.gguf --nothink --sizes 640x360,512x288 --loads 2 --quality --qsize 768x432 --qprompts norm --schema --cachetest
./run_vlm.sh holo31_08b_q640 Holo-3.1-0.8B.Q4_K_M.gguf Holo-3.1-0.8B.mmproj-Q8_0.gguf --nothink --no-speed --quality --qsize 640x360 --qprompts norm --schema
./run_vlm.sh holo31_08b_t1 Holo-3.1-0.8B.Q4_K_M.gguf Holo-3.1-0.8B.mmproj-Q8_0.gguf --nothink --threads 1 --sizes 768x432 --loads 2 --runs 5
./run_text.sh holo31_08b Holo-3.1-0.8B.Q4_K_M.gguf --nothink --threads 1 --sizes 30,80 --tag _t1
./run_vlm.sh qwen3vl_2b_cache Qwen3VL-2B-Instruct-Q4_K_M.gguf mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf --sizes 768x432 --loads 1 --runs 5 --cachetest --schema
./run_vlm.sh smolvlm500m SmolVLM-500M-Instruct-Q8_0.gguf mmproj-SmolVLM-500M-Instruct-Q8_0.gguf --quality --qsize 1024x576 --qprompts norm --schema
./run_vlm.sh smolvlm256m SmolVLM-256M-Instruct-Q8_0.gguf mmproj-SmolVLM-256M-Instruct-Q8_0.gguf --quality --qsize 1024x576 --qprompts norm --schema
echo QUEUE3_DONE
