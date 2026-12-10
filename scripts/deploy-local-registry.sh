#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
registry=incident-tracker-registry
export REGISTRY_NAMESPACE=127.0.0.1:5000
if ! docker container inspect "$registry" >/dev/null 2>&1; then
    docker run -d --name "$registry" -p 127.0.0.1:5000:5000 registry:2.8.3
elif [[ $(docker container inspect --format '{{.State.Running}}' "$registry") != true ]]; then
    docker start "$registry"
fi
for attempt in {1..20}; do
    if curl -fsS --noproxy '*' "http://$REGISTRY_NAMESPACE/v2/" >/dev/null; then
        exec bash scripts/deploy.sh "$@"
    fi
    sleep 1
done
echo 'The loopback registry is unavailable.' >&2
exit 1
