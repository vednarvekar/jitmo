# Cleanup

What was removed from the repo, why, and how to get it back. Nothing is lost: all of it is in git history.

**Get any file back:** `git show <commit>^:<path>` prints it, or `git checkout <commit>^ -- <path>` restores it. `<commit>` is the cleanup commit that removed it (find it with `git log --diff-filter=D -- <path>`).

## Phase 1: files removed

| Path | Why | How to get it back |
|---|---|---|
| `spikes/sp11-tauri/src-tauri/gen/` (4 JSON schemas, about 310 KB) | Written by the Tauri build every time. Not read by anything. | Build the spike (`cargo build`) or `git log` as above. Now git-ignored. |
| `spikes/sp11-tauri/src-tauri/Cargo.lock` (109 KB) | Lock file of a throw-away spike. The spike is outside the workspace and its result is in the Decision Log (D7). | `cargo generate-lockfile`, or git history. Now git-ignored. |
| `tools/extractor_ner/data/synth_train.txt` (470 KB) | Generated training text. Its own README says it is "not meant to be committed". | Run `gen_data.py` as in `tools/extractor_ner/README.md` (seeded). Folder now git-ignored. |
| `tools/router/metrics_after.json` (13 KB) | Output of `train_router.py`. Nothing reads it. The short `metrics_*.md` stay. | `train_router.py --tag after`. Now git-ignored. |
| `training/finetune_router_selfcontained.ipynb` (116 KB) | Generated copy of `finetune_router.ipynb` with an old copy of the data inside. | `node training/make_selfcontained.js`. Now git-ignored. |
| `spikes/sp1-router/data/train.jsonl` (315 KB) and `analyze.py`, `bench_runtime.py`, `final.py`, `run.py`, `run_encoder.py` | SP1 is decided (Decision Log: conditional pass). The shipped router came from `final2.py` and `tools/router/`, which stay. Training rows regenerate with `gen_data.py` (seed 7), which stays. | Git history. |
| `spikes/sp2-extractor/data/train_gen.txt` (93 KB) and `bench2.py`, `finetune.py`, `gen_train.py`, `score_fresh.py`, `score_ft.py` | SP2 failed and is decided (Decision Log: fail, rules plus a tagger instead). `extract2.py` (ported to `rules.rs`) and the blind set `data/fresh.txt` stay: tests read them. | Git history. |
| `spikes/sp3-planner/eval.py`, `extra.py`, `plan.py` | SP3 failed and is decided (fixed templates in V1). `RESULT.md` stays. | Git history. |
| `spikes/sp4-adapters/bench.py`, `bench2.py`, `make_adapters.py`, `probe.py`, `result_r2.json` | SP4 is decided (pass with caveats). `RESULT.md` stays. | Git history. |
| `server/` (`.gitkeep`, a 1-line README) | Empty placeholder for a beta-time update server. Also dropped from `exclude` in the root `Cargo.toml` and from the root README table. | Git history. |

Also changed: `.gitignore` now lists the generated things above so they cannot come back by accident; `spikes/README.md` points here.

About 1.4 MB of text and 29 files gone. The repo's real weight is in docs (about 108,000 words), which is phase 2.

## Checked and kept (and why)

| Path | Why it stays |
|---|---|
| `training/` (jsonl data, `finetune_router.ipynb`, `make_selfcontained.js`) | **Not old.** It is the Gemma tool-picker training data: made by `jitmo-gendata`, read by `tools/router/train_tool_encoder.py`, named in `crates/llm` and docs 14, 16, 19. |
| `training/train_local.py` | Small. Doc 16 mentions it. See question 2. |
| `tools/router/data/train.jsonl` (895 KB) | Read by `train_router.py` and `train_tool_encoder.py`. Regenerable from `gen_data.py`, but it is the data behind the committed head. See question 1. |
| `tools/extractor/dev*_set.txt` | Used by `OWN_SET` in `crates/model-worker/tests/split_eval.rs` and the READMEs. |
| `spikes/sp1-router/data/{test,test2,val,val2}.txt`, `final2.py`, `gen_data.py` | Tests and the router trainer read the data. `final2.py` exports the encoder (`models-src/router/README.md`). |
| `spikes/sp2-extractor/data/{fresh,doc4,test,val,val2}.txt`, `extract2.py` | `split_eval.rs`, the NER trainer, `measure_worker_memory.ps1` read them. |
| `spikes/sp5` to `sp8`, `sp9`, `sp10`, `sp11` rest | Small. `RESULT.md` files are the evidence. SP9 fixtures could be reused for security tests. |
| `models-src/router/head.json` | Shipped router head. |
| `config/jitmo-runtime.toml`, `app/src-tauri/runtime/jitmo-runtime.toml` | Different on purpose (dev paths vs bundled). Read by `audit.rs`, `runtime.rs`, `registry.rs`. |
| `scripts/bundle-runtime.ps1` | Used to build the app bundle. |
| `crates/`, `skills/`, `app/`, `testset/`, `.github/` | Protected. Nothing touched. |
| `founder/` (6 files, 14 KB) | Business notes. Phase 2 decision. |

## Tracked files that should not be (`.gitignore` check)

Found and removed: generated `gen/` schemas, a spike `Cargo.lock`, `synth_train.txt`, `metrics_after.json`, the generated notebook. Nothing else tracked matches an ignore rule (no `.onnx`, `.gguf`, `.log`, `target/`, `node_modules/`).

## Open questions for the owner

1. `tools/router/data/train.jsonl` (895 KB) can be rebuilt with `gen_data.py`. Remove it too?
2. `training/train_local.py` is the CPU fine-tune that was stopped. Remove it?
3. `training/router_train.jsonl` (818 KB) and `router_train_args.jsonl` (435 KB) are also rebuildable with `jitmo-gendata`, but the notebook uploads them as they are. Kept.
4. SP9 `fixtures.py`, `harness.py`, `eval.py` (24 KB) kept for future security tests.
5. Two doc links are already broken (`docs/README.md` and `docs/03-delivery/11 Action Plan.md` point to `12 Development Phases (Full Plate).md`). Not touched: the planning session owns those files.
