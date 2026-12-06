#!/usr/bin/env bash
# Start FinAlly in Docker (macOS/Linux). Safe to run repeatedly.
#   --build        rebuild the image even if it exists
#   --no-browser   don't open the browser
# FINALLY_PORT overrides the host port (default 8000).
set -euo pipefail

IMAGE=finally
CONTAINER=finally
VOLUME=finally-data
PORT="${FINALLY_PORT:-8000}"
URL="http://localhost:${PORT}"

build=false
open_browser=true
for arg in "$@"; do
  case "$arg" in
    --build) build=true ;;
    --no-browser) open_browser=false ;;
    -h | --help)
      sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg (try --help)" >&2
      exit 2
      ;;
  esac
done

cd "$(dirname "$0")/.."

if ! docker info >/dev/null 2>&1; then
  echo "Docker isn't running. Start Docker Desktop (or the Docker daemon) and try again." >&2
  exit 1
fi

if $build || ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "Building the $IMAGE image..."
  docker build -t "$IMAGE" .
fi

if [ -n "$(docker ps -q --filter "name=^${CONTAINER}$")" ] && ! $build; then
  echo "FinAlly is already running at $URL"
  exit 0
fi
docker rm -f "$CONTAINER" >/dev/null 2>&1 || true

env_args=()
if [ -f .env ]; then
  env_args=(--env-file .env)
else
  echo "No .env file found: starting with defaults (AI chat needs OPENROUTER_API_KEY; see .env.example)."
fi

docker run -d \
  --name "$CONTAINER" \
  --restart unless-stopped \
  -p "${PORT}:8000" \
  -v "${VOLUME}:/app/db" \
  "${env_args[@]+"${env_args[@]}"}" \
  "$IMAGE" >/dev/null

printf "Starting FinAlly"
for _ in $(seq 1 30); do
  if curl -fsS "$URL/api/health" >/dev/null 2>&1; then
    echo
    echo "FinAlly is running at $URL"
    if $open_browser; then
      if command -v open >/dev/null 2>&1; then
        open "$URL"
      elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$URL" >/dev/null 2>&1 || true
      fi
    fi
    exit 0
  fi
  printf "."
  sleep 1
done
echo
echo "FinAlly didn't answer within 30 seconds. Check the logs: docker logs $CONTAINER" >&2
exit 1
