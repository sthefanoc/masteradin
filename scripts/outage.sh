#!/bin/sh
set -eu
for service in queue db; do
    trap 'docker compose up -d --wait "$service"' EXIT
    docker compose stop "$service"
    docker compose exec -T web node -e '
      (async () => {
        const live = await fetch("http://api:8000/api/live")
        const ready = await fetch("http://api:8000/api/ready", { signal: AbortSignal.timeout(15000) })
        if (live.status !== 200 || ready.status !== 503) process.exit(1)
      })()'
    docker compose up -d --wait "$service"
    trap - EXIT
done
docker compose up -d --wait
