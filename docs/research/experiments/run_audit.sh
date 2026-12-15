#!/bin/sh
# Run the real engine (rules + MiniLM, no Gemma) over a corpus: run_audit.sh <label> <corpus path> [minilm dir]
# Needs the prebuilt jitmo-audit from main (V:\Code\Jitmo-sandbox\linux-target-e2e) and runs in the jitmo-rust image.
T=/sandbox/linux-target-e2e/release
M=${3:-/sandbox/models/minilm_tools}
mkdir -p /sandbox/approach-out
cd /repo
$T/jitmo-audit --worker $T/jitmo-model-worker --models $M --corpus "$2" --md /sandbox/approach-out/$1.md > /sandbox/approach-out/$1.log 2>&1
echo "$1 exit $?"
