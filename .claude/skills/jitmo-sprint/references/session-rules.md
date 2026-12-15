# Rules for work sessions (already in force)

## Machine

- Smart App Control blocks native builds on the owner's PC. Nothing unsigned runs on the host.
  Build, test and train in Docker: image `jitmo-rust` (Rust) and `jitmo-train` (Python, llama.cpp).
- The shared sandbox is `V:\Code\Jitmo-sandbox` (models, Cargo cache, results). Use your own
  target folder (`CARGO_TARGET_DIR=/sandbox/linux-target-<yourname>`) and your own container
  names, so you never stop another session's containers. Stop only what you started.
- At most three sessions at once. Training and audits share one PC; use `-t 3` for llama-server and
  `CARGO_BUILD_JOBS=4`.

- PowerShell scripts run as written under this PC's policy (`CurrentUser` RemoteSigned). Do not use `-ExecutionPolicy Bypass`; if a script does not run, fix the script or call Docker directly from Git Bash.
- The lead drives Colab (a free T4) through the owner's Chrome. Notebooks are self-contained and save after each model.

## Git

- Work on your own branch in your own worktree. Commit there.
- Git has no identity set. Copy the author from the latest commit and pass it each time:
  `git -c user.name="<name>" -c user.email="<email>" commit -m "..."` (read both with `git log -1 --format='%an|%ae'`).
- Do not push. Do not merge. Do not touch main. The lead merges and pushes.
- Commit messages say what changed in plain words and carry the before and after numbers.
- Model files are not in git. Keep them in the sandbox; the report says where.

## Docker recipes

Tests (the crates most changes touch):

```powershell
docker run --rm -v "<worktree>:/repo:ro" -v "V:\Code\Jitmo-sandbox:/sandbox" `
  -v "V:\Code\Jitmo-sandbox\linux-cargo\registry:/usr/local/cargo/registry" `
  -e CARGO_TARGET_DIR=/sandbox/linux-target-<you> -e CARGO_BUILD_JOBS=4 jitmo-rust `
  sh -c "cd /repo && cargo test --release -p jitmo-core -p jitmo-llm -p jitmo-connectors"
```

The end-to-end score (builds, starts Gemma, runs the audit, scores): `powershell -File tools\e2e\run.ps1 -Check`.

Python training and scoring: `docker run --rm -v "<worktree>:/repo:ro" -v "V:\Code\Jitmo-sandbox:/sandbox" jitmo-train python3 -I <script>`.

## Data and privacy

- `testset/e2e.txt` and `testset/heldout.txt` are never training data and never used to tune a prompt.
- New training rows are written fresh (a teacher model or by hand) and checked for overlap with every
  test set before use.
- The owner's name, email, files and accounts do not go into web searches, URLs or payloads.
- Web research: read pages, do not download or install anything from them.

## Reporting

Use `references/report-template.md`. Put big findings in the shared notes folder the lead names,
not in the message.
