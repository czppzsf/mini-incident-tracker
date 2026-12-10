#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${REGISTRY_NAMESPACE:?Set REGISTRY_NAMESPACE to a registry namespace you can push to}"
export IMAGE_TAG="${IMAGE_TAG:-1.0.0}"

[[ $(docker info --format '{{.OSType}}') == linux ]] || { echo 'Select the Linux Docker engine.' >&2; exit 1; }
if [[ $(docker info --format '{{.Swarm.LocalNodeState}}') == inactive ]]; then
    docker swarm init "$@" >/dev/null
fi
[[ $(docker info --format '{{.Swarm.ControlAvailable}}') == true ]] || {
    echo 'Use a Swarm manager.' >&2
    exit 1
}
node=$(docker info --format '{{.Swarm.NodeID}}')
labeled_nodes=$(docker node ls --filter node.label=incident_data=true --format '{{.ID}}')
if [[ -z "$labeled_nodes" ]]; then
    docker node update --label-add incident_data=true "$node" >/dev/null
elif [[ "$labeled_nodes" != "$node" ]]; then
    echo 'PostgreSQL is pinned to a different node or multiple nodes have its label.' >&2
    exit 1
fi

if ! docker secret inspect incident_tracker_db_password >/dev/null 2>&1; then
    openssl rand -hex 32 | tr -d '\r\n' | docker secret create incident_tracker_db_password - >/dev/null
fi

if [[ ${SKIP_PUBLISH:-0} != 1 ]]; then
    for component in frontend api; do
        image="$REGISTRY_NAMESPACE/incident-$component:$IMAGE_TAG"
        docker build --pull -t "$image" "$component"
        docker push "$image"
    done
fi
docker stack deploy --with-registry-auth -c stack.yml incident-tracker
