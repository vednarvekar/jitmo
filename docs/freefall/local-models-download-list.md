# Local models: download list (written before any download)

Date: 2026-12-17. Sizes are exact file sizes from the Hugging Face file listing
(`evidence/lvm/hf_sizes_*.txt`, made by `evidence/lvm/hf_sizes.py`). MB = 1,000,000 bytes.
All files go to `V:\Code\Jitmo-sandbox\lvm-models\` and are used only inside Docker
containers named `lvm-*` (2 CPUs, 6 GB RAM). Nothing runs natively on Windows.

A vision model in llama.cpp is two files: the language model (`.gguf`) and the image part
(`mmproj`). Both are counted.

## A. Under 1 GB per model: I download these on my own

| # | Model | Role | Files (exact) | Total | Licence |
|---|-------|------|---------------|-------|---------|
| A1 | Qwen3.5-0.8B (ggml-org) | tiny planner | Qwen3.5-0.8B-Q4_0.gguf 563.0 MB + mmproj-Q8_0 115.9 MB | 678.9 MB | Apache 2.0 |
| A2 | Holo-3.1-0.8B (H Company, quant by mradermacher) | tiny GUI planner / pointer | Q4_K_M 672.3 MB + mmproj-Q8_0 115.9 MB | 788.2 MB | Apache 2.0 |
| A3 | SmolVLM-500M-Instruct (ggml-org) | tiny general vision | Q8_0 436.8 MB + mmproj-Q8_0 108.8 MB | 545.6 MB | Apache 2.0 |
| A4 | SmolVLM-256M-Instruct (ggml-org) | smallest vision | Q8_0 175.1 MB + mmproj-Q8_0 103.8 MB | 278.9 MB | Apache 2.0 |
| A5 | whisper.cpp tiny.en, base.en, small.en | speech to text | q5_1: 32.2 + 59.7 + 190.1 MB; f16: 77.7 + 148.0 + 487.6 MB | 995.3 MB for all six | MIT |
| A6 | Moonshine tiny and base (ONNX, quantised) | speech to text | tiny about 28 MB, base about 63 MB | about 91 MB | MIT |
| A7 | Parakeet-TDT 0.6B v2, int8 ONNX (istupakov) | speech to text | encoder int8 636 MB + decoder int8 16.2 MB + small files | about 652 MB | CC-BY-4.0 |
| A8 | Vosk small English 0.15 | speech to text | 40 MB | 40 MB | Apache 2.0 |
| A9 | whisper.cpp source (git clone, built in Docker) | tool | a few MB | small | MIT |

Small pip packages (`pillow`, `psutil`, `vosk`, `onnx-asr`, `useful-moonshine-onnx`) and Chromium for
rendering test pages: tens of MB in total.

Already on disk, no download: `gemma-structured-Q4_K_M.gguf` (our structured Gemma 270M).

## B. Over 1 GB: I need the lead's OK before downloading

| Priority | Model | Why | Files (exact) | Total | Licence |
|----------|-------|-----|---------------|-------|---------|
| P1 | Qwen3-VL-2B-Instruct (Qwen official) | the task's first model; most likely to fit 8 GB | Qwen3VL-2B-Instruct-Q4_K_M.gguf 1,107.4 MB + mmproj-Q8_0 445.1 MB | 1,552.5 MB | Apache 2.0 |
| P1 | GUI-Owl-1.5-2B-Instruct (Alibaba/mPLUG, quant by mradermacher) | same size and layout as Qwen3-VL-2B but trained for GUI tasks; shows what GUI training buys | Q4_K_M 1,107.4 MB + mmproj-Q8_0 445.1 MB | 1,552.5 MB | MIT |
| P2 | Qwen3-VL-4B-Instruct (Qwen official) | Freefall's Mac default planner size | Qwen3VL-4B-Instruct-Q4_K_M.gguf 2,497.3 MB + mmproj-Q8_0 454.0 MB | 2,951.3 MB | Apache 2.0 |
| P2 | Qwen3.5-2B (unsloth) | newest 2B, natively multimodal; ScreenSpot-Pro 54.5 (vendor) | Q4_K_M 1,280.8 MB + mmproj-F16 668.2 MB | 1,949.0 MB | Apache 2.0 |
| P3 | Holo-3.1-4B (H Company, quant by mradermacher) | newest GUI-trained 4B | Q4_K_M 3,066.4 MB + mmproj-Q8_0 366.9 MB | 3,433.3 MB | Apache 2.0 |
| P3 | Gemma 4 E2B-it (ggml-org) | newest small Gemma with vision | Q4_0 2,841.5 MB + mmproj-Q8_0 557.4 MB | 3,398.9 MB | Apache 2.0 |

Ask: please approve **P1 and P2** (about 8.0 GB total). P3 only if time is left.

## C. Not downloaded, and why

- UI-TARS-1.5-7B (Q4_K_M 4,683.1 MB + mmproj-Q8_0 856.1 MB = 5.5 GB) and Fara-7B (Q4_K_M 4,683.1 MB +
  mmproj 1,354.2 MB = 6.0 GB): do not fit a 6 GB container together with the context, and no 8 GB laptop
  should be asked to run them. They are covered by published numbers and a size-based estimate only.
- Dexter-1-0.8B (Freefall's pointer model): the only weights are one 4,433.5 MB `model.safetensors` in a
  robot-policy folder layout (`pretrained_model/`), not GGUF. llama.cpp cannot load it. Not measured.
- Moondream2: the llama.cpp repo has the image part only (909.8 MB); the support status in current
  llama.cpp is unclear. Not measured; the 2B moondream has the same size class as Qwen3-VL-2B anyway.
- Fara1.5-4B (Q4_K_M 2,884.9 MB + mmproj 672.4 MB): same Qwen3.5-4B build as Holo-3.1-4B; skipped.
