#!/bin/sh
# Run a script inside a container with NO network, using the venv and the writable repo copy made by setup_env.sh.
# Usage (from the repo root): docs/freefall/evidence/run_in_env.sh /ev/<script> [args]
# The evidence folder is mounted read-only at /ev; Freefall's copy is /work/repo; the venv is /work/venv.
S="$1"; shift
MSYS_NO_PATHCONV=1 docker run --rm --network none --name "ffreview-run-$$" \
  -v "$(pwd -W)/docs/freefall/evidence:/ev:ro" \
  -v 'V:\Code\Jitmo-sandbox\freefall-src\work:/work' -w /work/repo jitmo-train /work/venv/bin/python -I "$S" "$@"
