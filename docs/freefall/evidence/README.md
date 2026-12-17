# Evidence for docs/freefall/source-review.md

All Freefall code was cloned into `V:\Code\Jitmo-sandbox\freefall-src` by a container and only read or run inside Docker (containers named `ffreview-*`). Nothing ran on the Windows host. Third-party login names (stargazers, forks) are kept outside the repo; only summaries are in `raw/`.

| Script | What it does | Output in `raw/` |
|---|---|---|
| `ff.sh` | read-only, no-network container with the clone at `/repo` | (helper) |
| `count_lines.sh` | lines per language and component | `line-counts.txt` |
| `lock_vs_pypi.py` | every pinned package and hash against PyPI (needs network) | `lock-vs-pypi.txt` |
| `msi_inspect.sh` | downloads the v0.3.0 MSI in a container, checks the hash, unpacks with 7z (never runs it) | `msi-inspect.txt` |
| `attestation_decode.mjs` | reads GitHub's build proof for a release file | `attestations.txt` |
| `social_fetch.sh`, `social_analyze.mjs`, `stargazers_*` | stars, forks, account ages (GitHub API, read only; the stargazer list itself returned 404) | `social-summary.txt` |
| `setup_env.sh`, `run_in_env.sh` | writable copy + venv, then run a script with the network off | |
| `gate_eval.py`, `gate_terminal.py` | 40 risky + 40 safe lines through the real safety gate | `gate-eval.txt`, `gate-terminal.txt` |
| `latency.py` | instant path timing (match alone and end to end over WebSocket) | `latency.txt` |
| pytest (`run_in_env.sh -m pytest`) | whole Python test suite | `pytest-full.txt` |
| `rust_tests.sh` | Rust workspace tests | `rust-tests.txt`, `rust-full.log` |

Other raw files are grep outputs: `hosts-in-source`, `dangerous-primitives`, `odd-hosts-and-primitives`, `subprocess-clipboard-creds`, `secrets-and-trackers`, `windows-todos-and-test-counts`, `git-log`.
Part C of `latency.py` (model path with a fake planner) timed out and is not reported.
