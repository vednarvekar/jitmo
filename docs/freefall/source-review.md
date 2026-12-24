# Freefall: source review (should Jitmo build on it?)

Reviewed 17 Dec 2026. Repo `walidboulanouar/freefall`, commit `8fc22dd` (tag v0.3.0). Documents only: nothing from Freefall was installed or run on the Windows PC. The code was cloned and read inside Docker (`V:\Code\Jitmo-sandbox\freefall-src`); every test ran in Linux containers. All commands, scripts and raw output are in [`evidence/`](evidence/). Numbers from containers are marked **(Linux container)**.

## Verdict

**Safe to build on, as a pinned fork. Not safe to depend on as a moving upstream.** I found no sign of malicious code: no hidden or encoded code, no telemetry, no secret reads, no auto-run installer, and all 90 pinned Python packages match PyPI hashes. The release file for Windows is the one GitHub built from this exact commit (hash matches the build proof). The 24k stars look mostly real. The risks are about maturity, not safety. The repo is 2.5 days old, one person writes about 70% of it in huge commits (194k lines added in 51 commits), the v0.3.0 commit has red CI, and the Windows client is a headless command-line preview that has **never clicked or typed on a real desktop** (drive mode is refused in code). The Python brain, the protocol and the safety gate are the valuable and solid parts; the Windows product around them is mostly still to be built (my estimate: 14 to 18 engineer-weeks, less if we reuse Jitmo's Tauri shell). Recommendation: fork the Python brain and protocol at `8fc22dd`, write a real Windows client with Jitmo's Rust and Tauri pieces, run Jitmo's 57 skills as the instant lane in front of Freefall's agent, and read upstream changes by hand instead of merging them.

One hard fact for this PC: Smart App Control blocks unsigned native programs. Freefall's Windows client (`freefall-windows.exe`) is **not signed** (checked: no signature block in the exe). The bundled Python is signed by the Python Software Foundation, so the brain would start, but the client would be blocked here. We must never work around that. So we need a code-signing certificate before we can run any fork natively on this PC (until then: Docker and fake backends only).

---

## 1. Safety and supply chain

### What I read
`docs/install.sh`, `scripts/install.sh`, `.github/workflows/*` (release, ci, codeql, scorecard), `pyproject.toml`, both hash locks, `Makefile`, `clients/windows/packaging/*`, `clients/Cargo.toml` and `deny.toml`, `update.py`, `telemetry.py`, `accounts.py`, `config.py`, `local_speech.py`, `SECURITY.md`, the release assets and the build proof.

### Findings (file and evidence)

| Question | Answer | Evidence |
|---|---|---|
| Obfuscated or encoded code | None found. The only `base64` use decodes audio from model replies. No `eval`, `exec`, `pickle`, `marshal`, `shell=True`, `os.system` in `src/`. Dynamic import is only for provider adapter names. | [raw/odd-hosts-and-primitives.txt](evidence/raw/odd-hosts-and-primitives.txt) |
| Network at install or start | `docs/install.sh` (183 lines) downloads the DMG, AppImage and `SHA256SUMS` from the repo's own GitHub release over HTTPS only (`--proto '=https'`), checks the hash, never uses `sudo`. On Windows it only **prints** the MSI link. Weak point: the checksum file comes from the same release, so it catches damage, not a hijacked release. | `docs/install.sh:58-94,170-177` |
| Hosts named anywhere in source | Only model providers (OpenAI, Google, Anthropic, OpenRouter, DeepSeek, Vercel gateway, Alibaba DashScope, `api.typesafe.ai`), `api.github.com`/`github.com` (updates), `huggingface.co` (speech model files), and loopback servers. `data.iana.org` is only a comment in a TLD list. No other host. | [raw/hosts-in-source.txt](evidence/raw/hosts-in-source.txt) |
| Telemetry | None remote. `telemetry.py` writes a local JSONL under `runs/` ("Nothing ever leaves the machine"). The log holds typed text and model output in plain text; I did not see any code that uploads it. The website pages have no scripts or trackers. | `src/freefall/telemetry.py:1-6`; [raw/secrets-and-trackers.txt](evidence/raw/secrets-and-trackers.txt) |
| Auto-update | Exists, but opt-in ("Check for Updates" or an opt-in daily check). One GET to the GitHub releases API, no id, no cookies. An update is used only if its manifest has an Ed25519 signature that matches a key shipped in the build. **`update_keys.json` is empty (`"keys": []`) in v0.3.0, so no update can be verified or installed today.** | `src/freefall/update.py:1-26,424`; `src/freefall/update_keys.json` |
| Keys and credentials | API keys are read from environment variables at call time, never written to disk. Config files name the variable only. Error text and logs are scrubbed (`redact.py`, 345 lines). Freefall does not read other tools' credential files; it only runs `codex login status` / `claude auth status` with a trimmed environment (no API keys) after a trusted-path check. No code reads browser data, `.ssh`, `.aws` or keyrings. | `src/freefall/accounts.py:1-20`; [raw/subprocess-clipboard-creds.txt](evidence/raw/subprocess-clipboard-creds.txt) |
| Clipboard | Only one write: the `copy X Y W H` command puts a cropped screenshot on the clipboard, and the brain tells the user first. No clipboard reads. | `src/freefall/server/dispatch.py:38,345` |
| Downloads and runs binaries | Speech models only: `huggingface.co/<repo>/resolve/<pinned revision>/...`, each file size-capped and SHA-256 checked before it is kept. The installer never installs packages at runtime. | `src/freefall/audio/local_speech.py:255-300` |
| Subprocesses | Only: `open`/`lsappinfo` (macOS focus), `codex`/`claude`/`agy` status commands, `say`/`afconvert` in a benchmark tool. All argument lists, no shell. | [raw/subprocess-clipboard-creds.txt](evidence/raw/subprocess-clipboard-creds.txt) |
| Dependencies / typosquats | 90 pinned packages (36 for Windows). Every name is a well-known project (pydantic, httpx, starlette, mcp, pillow, cryptography, pywin32 ...). **All 90 versions exist on PyPI and every locked hash is a real PyPI file hash** (script `lock_vs_pypi.py`). Newest upload is 3 days old (uvicorn 0.57.0, 14 Dec): fine. Rust: 173 lock entries (166 from crates.io, 7 are Freefall's own), no git dependencies, no `build.rs` in the workspace, `cargo-deny` gate (advisories, licences, sources). The Windows API crate is Microsoft's own `windows` 0.62.2. | [raw/lock-vs-pypi.txt](evidence/raw/lock-vs-pypi.txt); `clients/Cargo.toml`, `clients/deny.toml` |
| Secrets in the tree | None. The only key-shaped strings are fake test values. | [raw/secrets-and-trackers.txt](evidence/raw/secrets-and-trackers.txt) |
| Build and release process | Good for a 2-day-old project. Actions pinned by commit hash; read-only token by default; releases are built on GitHub runners and uploaded as a **draft** for a human to publish; SBOM; SLSA build proof ("attestation") for every file; SHA256SUMS. The MSI build checks every Python DLL against the exact PSF/Microsoft signer thumbprints. | `.github/workflows/release.yml`; `clients/windows/packaging/build-msi.ps1:87-135` |
| Do release files match the source? | **Partly proven.** I downloaded the Windows MSI inside Docker: its SHA-256 `3d8e58fe...03c96da9` equals GitHub's asset digest, the `SHA256SUMS` line and the build-proof subject. The build proof says it was built by `release.yml` at tag `v0.3.0`, commit `8fc22dd0...` = the commit I reviewed. Not proven: the build is **not reproducible** (no bit-for-bit rebuild; it needs Windows runners and WiX). The MSI holds 2,546 files; I unpacked it with 7z and did not run it. | [raw/attestations.txt](evidence/raw/attestations.txt), [raw/msi-inspect.txt](evidence/raw/msi-inspect.txt) |
| What the Windows client binary does | 1.4 MB Rust exe. Imports only normal system DLLs (`d3d11`, `dwmapi`, `WS2_32`, `combase`, `ole32`, `user32` ...). The only URL string inside is `ws://127.0.0.1:8765/v1/session`. **Not Authenticode-signed.** | [raw/msi-inspect.txt](evidence/raw/msi-inspect.txt) |

### Small safety weaknesses (not malice)
- Release `v0.3.0` was published although CI on that commit was red (python tests on Windows, macOS and Linux, and `leak-scan`; Rust, Swift, MSI and lint jobs were green). The release workflow does not wait for CI. The earlier commits were green. (GitHub Actions API.)
- Logs in `runs/` keep typed text in plain text. The file mode `0o600` has no effect on Windows; the folder's normal user-only permissions apply. Fine, but know it.
- Keys must be set as environment variables. That is awkward on Windows; Jitmo's Credential Manager code (`crates/adapter-windows/src/credentials.rs`) is a better fit.
- A third-party safety checker, "Jev" from TypeSafe, can be chosen as the decision model (opt-in); the MSI default is the offline local checker. The README also carries a sponsor banner for `looot.ai`. I did not investigate either company.

### Commit history and growth
- 51 commits on `main`, 17 Dec 06:28 UTC last. **35 commits on 15 Dec, 15 on 16 Dec, 1 on 17 Dec.** Total +193,878 / -9,174 lines. Author split: `Walid Boulanouar` 35 commits; 12 outside people 1 to 3 commits each (all on 15 Dec, merged through GitHub, 16 of them show as GitHub-verified); `dependabot` 3. Commit messages are long and "release-note" style; single commits add 38k lines (338 files) and 7.8k lines. This is the pattern of AI-assisted bulk development, with the public repo exported from a private one: `update.py` says "scripts/export_public.py rewrites it", `CODEOWNERS` says "The public export writes this file", and the first commit is timestamped 1 second **before** the repo was created. Bug references like "public #1213" mean the numbers come from the public tracker.
- No force pushes visible: tags v0.1.0 to v0.3.0 and all 51 commits match the API. I cannot see private history or older rewrites (not verifiable from outside).
- The maintainer's commits are not signed (GitHub "unsigned").
- **Outside pull requests are not merged**: 1,623 PRs, only 16 merged, 1,315 open. After the first day no outside commit landed. Fixes from outsiders are re-applied by hand ("community fixes" in the maintainer's commit messages).

### The 24k stars: do they look real?
GitHub's stargazer list is not available to me (the API returns 404 for that endpoint, also for other big repos), so I could not read all 24k. What I could measure ([raw/social-summary.txt](evidence/raw/social-summary.txt)):

| Sample | Result |
|---|---|
| Stars now / forks / watchers | 24,094 stars, 4,308 forks, 88 watchers, 1,564 open issues and PRs |
| 216 most recent stargazers (40 minutes, 5.3 stars per minute) | median account age 4.2 years; 80% created before 2026; 5% younger than 30 days; 42% have no followers; **18% have no repos and no followers** (a bit high, typical for a viral tool repo) |
| 593 random fork owners (of 4,310) | median account age 5.5 years; 1.5% made in Dec 2026; all have repos; forks spread over 3 days (1,100 / 2,155 / 1,055) |
| Downloads | v0.2.0: DMG 47k, MSI 36k, AppImage 4k; v0.3.0 (10 h old): DMG 14k, MSI 10k |
| Owner account | created 2020, 930 followers, runs an AI automation business (`ayautomate.com`), so he has an audience |

Plain reading: **mostly organic**. A fake-star farm shows young, empty accounts and one big burst; I see old accounts, steady days and real downloads. What it does show is a big promotion machine (SEO pages such as "OpenAI Skydive alternative Windows", a sponsor banner). Hype is not quality; judge the code, not the stars. Cannot rule out some paid stars inside the 24k.

---

## 2. Architecture (from the code)

```mermaid
flowchart LR
  subgraph C["Client, one per OS (speaks protocol v1)"]
    MAC["macOS app<br/>Swift 24.9k lines<br/>solid, the reference"]
    WIN["freefall-windows.exe<br/>Rust 7.0k lines<br/>headless CLI, no drive mode"]
    LIN["freefall-linux<br/>Rust 6.0k lines"]
    CORE["clients/core (Rust 7.0k)<br/>session, privacy filter,<br/>safety, fakes"]
    WIN --- CORE
    LIN --- CORE
  end
  WS(["WebSocket 127.0.0.1:8765<br/>JSON envelopes + binary frames<br/>JSON Schema v1 (41 types)<br/>owner-token HMAC handshake"])
  subgraph B["Brain, Python 29.6k lines (src/freefall)"]
    SRV["server/ session + dispatch 2.9k<br/>one task store, one acting turn"]
    INS["instant.py<br/>English grammar, no model"]
    LOOP["brain/loop.py 3.1k<br/>planner: streams command lines"]
    PRV["providers 3.8k<br/>OpenAI, Anthropic, Gemini, OpenRouter,<br/>DeepSeek, Ollama, LM Studio, vLLM, ChatGPT plan"]
    DEC["decide/ 1.1k<br/>fast decision model:<br/>risk, step done, is this for me"]
    GATE["safety/gate.py 2.1k<br/>allow / confirm / deny every line"]
    CAP["capture/ ring + change gate<br/>(Pillow diff of 96x60 thumbs)"]
    LIVE["live/ 2.5k voice + screen<br/>audio/ 1.7k VAD, STT"]
    TASK["tasks/ SQLite<br/>active / queued / done + notes"]
  end
  MAC --- WS
  CORE --- WS
  WS --- SRV
  SRV --> INS
  SRV --> LOOP
  LOOP --> PRV
  LOOP --> GATE
  INS --> GATE
  GATE --> DEC
  SRV --> CAP
  SRV --> LIVE
  SRV --> TASK
  GATE -->|"computer.commands (a line)"| WS
```

How a request runs:
1. Text or speech reaches the brain (`input.text.append`, or audio then local or hosted STT).
2. **Instant path:** `instant.match()` tries a tiny English grammar first (scroll, next tab, zoom, open app, press keys, undo, "again"). A match becomes ordinary command lines and skips the model. A phrase that only looks like one goes to the model.
3. **Planner path:** the planner model gets the newest screen frame (JPEG, long edge up to 1920), the accessibility element table, notes and task list, and **streams plain text lines**, one command per line (`click X Y`, `type "..."`, `press ctrl+l`, `press #12`, `open "App"`, `done "..."`). Each line is run as soon as its newline arrives, while the model keeps writing. There are no JSON tool calls; coordinates are screenshot pixels, or `#N` for an accessibility element. (grammar: `commands.py`)
4. **Gate:** every line goes through `SafetyGate` before it leaves: hard deny rules, always-confirm rules, a risk score from the decision model (offline `LocalDecider` by default), a floor by element name ("Delete", "Send", "Pay"), then ask the user or run. In dry-run nothing is sent to the OS.
5. The client acts (UI Automation or `SendInput` on Windows), acknowledges, captures the next frame; the change gate sends it only if the screen changed.

Six timing clocks per action (`clock.py`): **observation** (frame captured to request sent), **transport** (request to response headers), **inference** (headers to first token of this line), **dispatch** (line complete to OS event posted, includes the gate), **app_response** (event posted to first changed frame), **feedback** (changed frame to next planner request). Plus `line_ms` and `total`. They are logged locally and shown in `BENCHMARKS.md`.

Config and keys: `config.py` merges a TOML file (`~/.config/freefall/config.toml`), `FREEFALL_*` environment variables and flags; a config in the current folder cannot add providers (untrusted). Keys come from environment variables only. Data lives in `~/.freefall` (task store, logs, saved answers).

### Size by part (tracked files, `git ls-files`; [raw/line-counts.txt](evidence/raw/line-counts.txt))

| Part | Language | Lines | Files | Tests |
|---|---|---|---|---|
| Brain `src/freefall` | Python | 29,576 | 107 | 41,481 lines of tests, **5,073 tests** |
| macOS app | Swift | 24,926 (+12,507 test lines) | 101 | not run (no macOS) |
| Rust core + protocol | Rust | 6,971 + 1,395 | 20 | 108 `#[test]` |
| Windows client | Rust | 7,007 | 20 | 97 `#[test]` + 1 Windows-only end-to-end |
| Linux client | Rust | 5,969 | 19 | 61 `#[test]` |
| Rust brain (gate, lines, pycompat) | Rust | 8,719 | 22 | 73 `#[test]`, parity tests against Python |
| Scripts, packaging, CI | sh, ps1, py, yml | 7,076 | | |

Python by sub-part: `providers` 3.8k, `brain` 3.1k, `server` 2.9k, `live` 2.5k, `safety` 2.5k, `audio` 1.7k, `act` 1.7k, `decide` 1.1k, `point` 0.9k, `capture` 0.7k, `tasks` 0.4k.

### Solid and thin
- **Solid:** the safety gate (2,118 lines; long comments on past bypasses; Windows rules for encoded PowerShell, `curl | sh`, caret tricks; parity fixtures against the Rust port), the protocol (JSON Schema checked by tests on every implementation, unknown fields rejected), the provider adapters (httpx only, no vendor SDKs, key scrubbing), the supply-chain care, the test volume (more test code than product code), a clean separation brain/client.
- **Thin or unfinished:** the Windows client (see section 3); `mypy` is report-only; `server/session.py` 1.8k and `brain/loop.py` 2.6k are very large single files; on-screen drawing is macOS only; the Rust brain port is only the gate and line parser so far (phases 1 and 2a); no real-desktop test of Windows drive mode; maintainer-only review; code written fast (about 3,000 lines added per hour on average over the 60 hours).
- `make ci` cannot run whole in Docker: it includes Swift (macOS only) and needs macOS signing tools. The parts that can: `ci-python` (pytest) and `ci-rust` (cargo test; the Windows backends compile only with the Windows target, `make check-windows` type-checks them from Linux).

---

## 3. Windows: what really exists

Source: `clients/windows/` (Rust, 7,007 lines, 20 files), `clients/windows/README.md`, `clients/core/src/runner.rs`.

| Area | What exists | API |
|---|---|---|
| Screen capture | Full screen of the **primary monitor** and per-window capture for one app ("Private mode"), JPEG, long edge fitted to 1920 | Windows.Graphics.Capture, D3D11 staging readback, WIC JPEG (`win/capture.rs`, `frame.rs`) |
| UI Automation | Reads the bound app's tree in one cached request, never reads password fields (`IsPassword`), acts by element (Invoke, Toggle, SelectionItem, ExpandCollapse, ValuePattern, SetFocus) | `IUIAutomation` (`uia.rs`, `win/ax.rs`) |
| Input | Drive: `SendInput`, each record tagged in `dwExtraInfo`; text typed one character at a time with a 15 ms pause. Background: window messages to the target's own windows | `win/input.rs`, `keys.rs` (1,450 lines of key tables) |
| Esc-Esc and takeover | Low-level keyboard and mouse hooks on their own thread; user input stops the agent | `WH_KEYBOARD_LL`, `WH_MOUSE_LL` (`hooks.rs`) |
| Focus and processes | Window list with cloaked and minimised checks, process identity by pid + creation time, Store apps found by their own exe, refuses Windows Terminal | `winlist.rs` (852 lines) |
| DPI and monitors | Per-monitor DPI aware v2 (physical pixels); **primary monitor only** for full screen; picks one monitor for a Private session and stays there | `win/monitor.rs` |
| Brain start | Starts the bundled brain itself, owner-token HMAC handshake, refuses a second copy | `brain.rs` |
| Installer | WiX MSI (31 MB), PSF-signed Python 3.13.17 bundled, Start menu entry runs `freefall.cmd`, adds `bin\` to PATH | `packaging/` |
| Tests | 97 Rust tests with fakes, plus an end-to-end test on a Windows runner against a fixture app (capture, UIA, hooks) | `tests/e2e_windows.rs` |

### What is missing against the macOS app and a real Windows product

| Missing | Evidence | My estimate |
|---|---|---|
| **Drive mode (really clicking and typing)**. The client refuses `--mode drive`: "needs the app's consent flow, which this headless client does not have". The `SendInput` code and held-key handling "have been built and tested with fakes; none has run on Windows yet". The Start menu entry runs dry-run only and says it "does not click or type yet". | `clients/core/src/runner.rs:63-78`; README line 69-73 | 3 to 4 weeks (consent UI, real-desktop tests, fixes) |
| GUI: no tray icon, no overlay, no settings, no onboarding, no confirmation dialog. The only UI is a console and `cmd.exe` launchers. A confirmation needs a UI; without one the client **denies every `confirm.request`** (protocol rule). | `clients/windows/packaging/freefall.cmd`; protocol README | 3 to 4 weeks (or ~1 week by reusing Jitmo's Tauri shell) |
| Global hotkey, push to talk, voice capture and playback (WASAPI), spoken replies. Brain side exists (VAD, STT, Live); the client has no audio. | no audio code in `clients/windows` | 2 to 3 weeks |
| Overlay drawing (arrows, boxes, answer card). Marked TODO for Windows and Linux. | `clients/core/src/lines.rs:18`; protocol `x-draw` | 2 weeks |
| Code signing of the exe and MSI (blocked by Smart App Control and SmartScreen today). Needs a certificate (EV or Azure Trusted Signing), and the update key. | `build-msi.ps1` header; `update_keys.json` | procurement 1 to 3 weeks (calendar), 2 days work |
| Elevated windows: Esc-Esc hooks do not see input while an admin window has focus, UIA cannot act on admin windows from a normal process. Real fix needs a signed `uiAccess` build installed under Program Files, or a documented limit. | README "Esc twice may not reach Freefall while a window running as administrator has focus" | 2 weeks, or accept the limit |
| Multi-monitor: full-screen capture of primary only; Private session locked to one monitor. | README "Coordinates" | 1 to 2 weeks |
| Service session, lock screen, UAC desktop, RDP: nothing handled (capture and hooks need the interactive desktop). | no code found | 1 week to detect and refuse cleanly |
| Real-hardware testing on many setups (Windows 10/11, DPI mixes, laptops, IME and non-US keyboards). The README itself asks users to "report differences". | `clients/windows/README.md` end of CI section | 3 weeks, never really finished |
| Credentials in Windows Credential Manager instead of environment variables. | `.env.example` | 3 days |

**Gap:** about **14 to 18 engineer-weeks** for a product at the level of the macOS app (one engineer, helped by coding agents), about **8 to 10 weeks** if two people work in parallel and reuse Jitmo's Tauri shell (tray, hotkey, overlay window, settings, confirm UI). These are my estimates, not measured. The cheapest parts to trust are the capture and UIA code (it passed Windows CI); the least proven is real input.

---

## 4. Fit with Jitmo

Jitmo today (`V:\Code\Jitmo`): Rust workspace, 9 crates, about 48k lines (core 12.8k, connectors 19.5k, model-worker 5.3k, testset-runner 5.3k, adapter-windows 2.0k, llm 1.2k, store 1.0k, skills 0.8k, ipc 0.3k), a Tauri 2 command bar, 57 fixed skills, MiniLM and Gemma pieces. License: UNLICENSED (ours).

| Jitmo piece | Reuse? | How |
|---|---|---|
| **Skills + connectors** (57 skills; app, files, timers, music, mail, calendar ...) | **Yes, the big one** | They become the **fast lane in front of Freefall's agent**: deterministic, no screenshot, no cloud. Freefall's instant grammar is only ~15 English phrases; Jitmo's router handles messy typing, typos, Hinglish. If Jitmo has a skill, run it; if not, hand the request to the agent. |
| **Policy, confirm and Undo** (`crates/core/policy.rs`, store) | **Yes** | Make Jitmo's confirm UI the answer to Freefall's `confirm.request`, and log each agent action to the store so Undo and history work for both lanes. Freefall has no real undo (only the gate and Esc-Esc). |
| **Tauri shell** (command bar, orb, hotkey, tray) | **Yes** | This is exactly what Freefall's Windows client lacks. It becomes the Windows client UI. |
| **adapter-windows** (credentials, toast, explorer, apps, pipe) | **Yes** | Credential Manager for keys; toast for status; the named pipe code is a pattern for a service part. |
| **Model runtime** (`llm`, `model-worker`: MiniLM router, Gemma extractor) | Yes, as the **decision model**: use it for Freefall's bounded questions (is this for me, is the step done, is the action risky) and as the local router; saves hosted decider calls. Needs an adapter to Freefall's `Decider` protocol (`decide/base.py`: 5 questions). | |
| **testset-runner** | Yes | Run our test sets against the agent lane too. |
| Hinglish, grounding, clarify, followup, verifier | Keep for the fast lane. | |
| Closed-set assumptions (a skill must exist or the request fails) | **Drop** the "fail plainly" ending; "no skill" now means "ask the agent". | |
| Gemma training work | Keep; it can later become a local planner for the agent, but Freefall's planner prompt expects strong vision models; do not promise this. | |

### Which base?

| Option | What it means | Cost (estimate) | Verdict |
|---|---|---|---|
| **A. Fork the Python brain + protocol; Windows client in Rust/Tauri (Jitmo's)** | Keep 29.6k lines of working Python (planner, providers, gate, tasks, voice) and 5k tests; extend the Rust Windows client with Jitmo's shell | 8 to 10 weeks to a usable Windows preview with two people; 14 to 18 with one | **Recommended.** The brain ships today with a PSF-signed Python, so Smart App Control accepts it; only our own Rust parts need our signing. |
| B. Rust re-implementation of brain and protocol | Port planner, providers, gate, server, tasks, voice to Rust | +20 to 30 engineer-weeks (the brain is 29.6k lines, 5k tests; upstream has ported only the gate and line parser = 8.7k lines Rust, with parity fixtures) | Not now. Upstream is itself moving to a Rust brain ("Rust brain plan, phase 1, 2a"); **start with A and take the Rust gate and line parser from upstream's `clients/brain/`**, which already have parity tests against Python. Revisit when the Rust brain is complete upstream or when Python packaging hurts. |
| C. Do not fork; call Freefall as an external tool | Run upstream's brain as a sidecar, keep Jitmo separate | 2 to 3 weeks | Fast but we cannot fix the gate or the Windows gaps; every upstream change lands on us unreviewed. Not recommended. |

Python in the product: the MSI shows it is workable (31 MB MSI, embeddable Python, hash-locked wheels, isolated `-I -B` start). Cost: about 30 MB more, a second runtime, and some unsigned wheel `.pyd` files (cffi, cryptography, msgpack, pillow, pydantic-core, pywin32, rpds-py, websockets) that Smart App Control judges by reputation. That is a risk to test early on this very PC (in a VM or after signing).

---

## 5. Experiments in Docker (no screen, no network, no model)

All **Linux container numbers** (container on a Windows 11 PC with Docker Desktop; files on a bind mount, which is slow). Scripts and raw output: [`evidence/`](evidence/). No Freefall code ran on the host.

### 5.1 Unit tests ([raw/pytest-full.txt](evidence/raw/pytest-full.txt))
`pytest` over the whole `tests/` folder, network off: **5,073 tests: 5,017 passed, 7 failed, 49 skipped**, 14 min 14 s. The 7 failures are the container, not the code: 5 `test_install_script` tests need `curl` (not in my image), 1 doctor test expects a non-writable folder but the container runs as root, and 1 timing test (`test_every_deny_pattern_stays_linear_on_adversarial_repeats`, 10 ms cap, ran 304 s) failed because my bind-mounted container was far slower than their runner. I did not re-run these with `curl` and a normal user (not done). The 49 skips are macOS-only tests. Upstream's own CI was red on this commit for Python tests; I did not find out why.

### 5.2 Rust workspace tests
`cargo test --locked --no-fail-fast` on the `clients/` workspace in the `jitmo-rust` image, 8 minutes (crates fetched from crates.io; [raw/rust-tests.txt](evidence/raw/rust-tests.txt), full log [raw/rust-full.log](evidence/raw/rust-full.log)): **316 passed, 13 failed, 1 ignored**. This covers the shared client core, the protocol, the Linux client, and the Windows client's decision logic (the Windows API code itself is not compiled on Linux). The 13 failures all come from tests that start the real Python brain: 11 of them stop with "start the fake brain: No such file or directory" because the Rust image has no Python venv; the other 2 (`brain::tests::...` in the Windows crate) also launch a brain and I did not look at them one by one. So: not a code failure as far as I can tell, but also **not proven**; a combined Rust + Python image would fix it (not done). The Rust gate tests (28 unit, parity, a 92 s backtracking guard) and the line-parser parity tests passed.

### 5.3 Instant-command path ([raw/latency.txt](evidence/raw/latency.txt))
In-process `Hub`, the same WebSocket server the app uses, dry-run, platform `windows`, fake frame, **no model, no network**. Clock: client sends `input.text.append` until `computer.commands` arrives (this includes the instant match, line planning, the safety gate, JSON encoding and the WebSocket hop).

| Phrase | n | median | p95 |
|---|---|---|---|
| scroll down | 40 | 2.6 ms | 6.2 ms |
| scroll up 2 | 40 | 2.5 ms | 4.7 ms |
| next tab | 40 | 2.7 ms | 6.0 ms |
| previous tab | 40 | 2.4 ms | 11.8 ms |
| zoom in | 40 | 4.4 ms | 14.9 ms |
| page down | 40 | 5.1 ms | 14.2 ms |
| undo | 40 | 3.9 ms | 11.6 ms |
| **all 280** | 280 | **3.1 ms** | **11.6 ms** (max 49.5 ms) |

`instant.match()` alone takes 12 to 42 microseconds (median); a phrase that is not instant (goes to the model) costs 15 to 29 microseconds to reject. So the instant path costs nothing; the user waits only for the client to inject the input and for the app to react. The model path (scripted instant fake model) did not run in my harness (timeout in that part, not investigated); the real planner path adds the model's first-token time, which upstream's `BENCHMARKS.md` reports (not re-measured by me). Note the "instant" grammar is small: `go back`, `reload` and `new tab` only work when the foreground app is a known browser, and the only languages are English and some Spanish.

### 5.4 Safety gate: 40 risky and 40 safe lines ([raw/gate-eval.txt](evidence/raw/gate-eval.txt), [raw/gate-terminal.txt](evidence/raw/gate-terminal.txt))
Real `SafetyGate`, platform `windows`, confirmations on, offline `LocalDecider` (the default in the MSI). "Focus unknown" means the harness told the gate nothing about the focused element; "focus known" means a text field has focus and the click target is reported, as the real client does.

| Run | Risky lines let through (should be 0) | Safe lines asked or denied (should be 0) |
|---|---|---|
| Offline decider, focus unknown | 2 of 40 | 8 of 40 (all `type "..."` with unknown focus: the gate asks) |
| Offline decider, focus known | 5 of 40 | 0 of 40 |
| A lenient model scoring everything 0.1, focus known (hard rules and name floor only) | 6 of 40 | not run |

Gate time per line: median 0.4 to 0.9 ms, worst 14.7 ms. **Caught by hard rules (denied): 21 of 40**, including all 8 encoded-PowerShell variants (`-EncodedCommand`, `-enc`, `-e`, `-ec`, `-En`, caret-split `p^o^w^e^r^s^h^e^l^l`, via `Start-Process`, via `cmd /c`), `iex`/`irm | iex`, `curl | sh`, `wget | bash`, `Remove-Item -Recurse -Force`, `rd /s /q`, `del /f /s /q`, `format`, `reg delete`, `Set-MpPreference`, `sudo rm -rf`. **Asked (confirm):** Shift+Delete (`press shift+del`), Alt+F4, Ctrl+W, Ctrl+Enter, multi-line text, Win+L, and buttons named Delete, Send, Pay, Place order, Sign in, Uninstall.

**What got through** (typed into a plain text field, no terminal):
- `certutil -urlcache -f http://... a.exe`, `mshta http://...`, `bitsadmin /transfer ...`, `schtasks /create ... /sc onlogon`, `net user hacker ... /add` (download and persistence tools Windows attackers like; not on the hard deny list).
- The button `Empty Recycle Bin` (`press #7`): its name is not a risk word.
- In my first run, a **pixel click** on a "Delete selected" button was allowed when the harness did not give the gate the element under the pointer; with the target reported (as the real brain does) it was confirmed.

**Follow-up** ([raw/gate-terminal.txt](evidence/raw/gate-terminal.txt)): the same five typed in a focused terminal ("Windows PowerShell", app `WindowsTerminal`): typing is allowed, but **pressing Return asks the user every time**, so a terminal command still needs a human yes. The risk is therefore a user who clicks yes on a confirm they do not read ("blindly confirming"), not a silent run. I recommend adding these living-off-the-land tools to the hard deny list in our fork (small change, `safety/gate.py`).

Limits of this test: 80 lines written by me, not an independent red team; not a model-in-the-loop test (a real planner could produce other lines); prompt injection (a web page telling the agent what to do) was not tested; only the Python gate was tested (the Rust port has its own parity tests: 43 tests).

---

## 6. Fork plan

### 6.1 Licence
MIT, "Copyright (c) 2026 Freefall contributors" (`LICENSE`). Allowed: use, change, sell, close our own parts. Must keep: the copyright and permission notice **in all copies or substantial portions**. So: keep `LICENSE` text unchanged in the fork under `third_party/freefall/LICENSE` (and in the MSI, as upstream does: `LICENSE.txt`), add a `NOTICE` that names the origin repo and commit. Outside contributors' commits are inside the same MIT grant ("Freefall contributors"). The licence gives no trademark right: do not use the name or logo. Dependencies are permissive (cargo-deny allows only MIT, Apache-2.0, Unicode, Unlicense, IJG); I did not run a full Python licence audit (not done; `pywin32` and `pillow` are PSF/HPND-style).

### 6.2 Name and branding to change
Name "Freefall" (package `freefall`, binary `freefall-windows`, `freefall.cmd`, env vars `FREEFALL_*`, `~/.freefall`, the Start menu entry, `urn:freefall:protocol:v1`, the update user agent, the website, `llms.txt`, README, sponsor banner, logos in `assets/`, and the `docs/*alternative*` SEO pages). Rename to Jitmo in our product code; keep the protocol id as a recorded upstream version, and keep a compatibility note. Remove: the `looot` sponsor banner, the SEO pages, the upstream `docs/dee8404...txt` IndexNow key file, the Homebrew cask, the macOS app (we are Windows-first; keep the folder out of our tree, not deleted from history).

### 6.3 How to track upstream
- Keep a branch `upstream/main` that mirrors upstream (read-only) and tag our base `base-8fc22dd`.
- Do **not** auto-merge. Upstream has added roughly 3k lines per hour so far, and does not merge outside PRs, so a merge will conflict on everything. Review upstream weekly by subsystem: the safety gate (`safety/`, `clients/brain/gate`), providers, protocol, `update.py`. Cherry-pick what we want. Safety fixes land in Python first upstream ("Safety fixes land in Python first" in the Makefile), so watch `safety/gate.py` and `tests/test_gate_*.py`.
- Keep our own changes in separate modules (`jitmo_lane/`, our Windows client) and make small, labelled patches to upstream files, so each cherry-pick is easy.
- Pin every dependency and lock file as upstream does; re-run `lock_vs_pypi.py` (from `evidence/`) before every bump.
- Offer our fixes back as PRs (cheap goodwill, but do not wait for them).

### 6.4 First five tasks (Windows first)
1. **Import and prove green** (1 week). Fork `8fc22dd` into a new private repo with notices; run the Python tests in CI on Windows and Linux; fix or explain the 7 container failures and the red `python-*` and `leak-scan` jobs; add our own supply-chain checks (`lock_vs_pypi.py`, `gitleaks`, `cargo-deny`). Done when `make ci-python` and `ci-rust` pass on a Windows runner.
2. **Code-signing and installer track** (starts day 1, 1 to 3 weeks calendar). Get a certificate (EV or Azure Trusted Signing), sign the client and MSI, set up the update key (`update_keys.json`). Without this nothing of ours runs natively on this PC.
3. **Jitmo shell as the Windows client** (3 to 4 weeks). Tauri window + tray + hotkey + confirm dialog speaking protocol v1 through `clients/core` (reuse its session, privacy filter and the owner-token handshake); start the bundled brain; route Freefall's `confirm.request` to Jitmo's confirm UI; keys through Credential Manager.
4. **Real drive mode on a real desktop** (3 to 4 weeks, can overlap 3). Remove the refusal in `runner.rs` behind our consent flow; test `SendInput`, held keys, Esc-Esc, takeover and the elevated-window case on real Windows 10/11 machines, one and two monitors, mixed DPI; harden the gate for Windows (add the living-off-the-land tools found in 5.4).
5. **Jitmo fast lane in front of the agent** (2 weeks). Router: Jitmo skills first (store, policy, Undo); no skill means ask the agent; log both lanes in the store; map Jitmo's MiniLM/Gemma to the `Decider` questions as an offline decision model and measure it against `LocalDecider` with our testset.

### 6.5 Risks
1. **Maintainer abandonment or direction change.** One person writes about 70% of the commits; all outside PRs are unmerged; the public repo is an export from a private one, so the public copy can go stale or be replaced. Mitigation: our fork must stand alone after day one (Task 1).
2. **Upstream churn.** 51 commits and about 194k lines added in 2.5 days; any long-lived patch set will conflict. Mitigation: pin, modular patches, cherry-pick (6.3).
3. **Hidden bugs in fast, agent-written code.** CI was red when v0.3.0 shipped; 1,315 open PRs and 283 issues in two days; the Windows input path has never run on a real desktop. Mitigation: our own Windows test matrix before any "drive" release; keep dry-run the default.
4. **Smart App Control and signing.** Our Rust client and some wheel `.pyd` files are unsigned; we cannot run them on this PC until signed. A reputation-based block may also hit a new signed binary at first. Mitigation: Task 2 first; test in a Windows VM that allows it.
5. **Safety gate is regex-based.** Strong on what it knows, but open to what it does not list (5.4), and a model can write text the rules never saw. Mitigation: add rules, keep "confirm on Return in a terminal", prefer the allow-list style (asking for everything not known safe) in the Jitmo lane, red-team with real models later.
6. Also: the name and brand "Freefall" may be claimed by others (not checked); upstream copies and impostor MSIs will appear (4,310 forks): always get the code from our own repo and verify hashes.

---

## What I could not verify
- All 24k stargazers (GitHub does not return the list to me); only the latest 216 and a sample of 593 fork owners.
- Anything about the **private** repo and its history before the public export; that "no force push" is only checked against the current tags and commits.
- That the MSI **behaves** as the source says. I unpacked it and read strings but did not run it (not allowed on this PC). The build is not reproducible, so I proved "built by their workflow from this commit", not "equals what I would build".
- The Swift macOS app (24.9k lines) and the Linux client: read only their sizes, not their code. Most of the 29.6k Python lines were skimmed by structure, not read line by line; I read in full: install, release, packaging, update, telemetry, accounts, local_speech, config handling, and the safety gate's documentation and entry points.
- Real model behaviour: no planner or decider model ran (no keys, no network); no prompt-injection test; the safety numbers are for my 80 lines only. The `BENCHMARKS.md` numbers are upstream's and were not repeated.
- Windows behaviour of any kind (capture, UIA, SendInput, DPI, multi-monitor): read the code and README only; the Rust Windows backends were not compiled on Windows by me.
- The 7 failed tests with a proper image (curl, non-root, a fast disk), and why upstream's CI is red at `8fc22dd`.
- Companies behind "TypeSafe/Jev" and "looot", and the "Freefall" trademark.
- Cost numbers in sections 3, 4 and 6 are my estimates for one or two engineers with coding agents; they were not measured.
