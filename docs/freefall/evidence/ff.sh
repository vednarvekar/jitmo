#!/bin/sh
# Run a shell command inside a throwaway container with the Freefall clone mounted READ-ONLY at /repo.
# Network is off. Usage: ff.sh 'command'
MSYS_NO_PATHCONV=1 docker run --rm --network none --name "ffreview-$$" \
  -v 'V:\Code\Jitmo-sandbox\freefall-src\repo:/repo:ro' -w /repo jitmo-train sh -c "$1"
