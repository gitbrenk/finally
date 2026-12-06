#!/usr/bin/env bash
# Stop and remove the FinAlly container (macOS/Linux). Your data volume is kept.
set -euo pipefail

CONTAINER=finally

if [ -n "$(docker ps -aq --filter "name=^${CONTAINER}$")" ]; then
  docker rm -f "$CONTAINER" >/dev/null
  echo "FinAlly stopped. Your portfolio is kept in the finally-data volume."
else
  echo "FinAlly isn't running."
fi
