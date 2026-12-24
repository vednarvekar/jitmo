#!/bin/sh
# Rust client workspace tests inside the jitmo-rust container (network ON to fetch the 166 locked crates, from crates.io only).
# Uses the writable repo copy and the venv made by setup_env.sh. On Linux the Windows backends are not compiled (cfg(windows)):
# this runs every decision test, the fakes, the protocol/gate/lines parity tests and the Linux client unit tests.
cd /work/repo/clients
export CARGO_TARGET_DIR=/work/target-clients FREEFALL_PYTHON=/work/venv/bin/python
cargo --version
cargo test --locked --no-fail-fast > /work/rust-full.log 2>&1
grep -E "^(test result|     Running|error)|FAILED" /work/rust-full.log
echo "--- first failure detail:"; grep -m1 -A12 "^---- " /work/rust-full.log
