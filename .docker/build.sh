#!/bin/sh
# Registry selection runs before Docker resolves FROM; no host Python is needed.
set -eu
set -f
trap 'exit 130' INT
trap 'exit 143' TERM
target=local
case "${1:-}" in
    '') [ "$#" -eq 0 ] || exit 2 ;;
    --render) [ "$#" -eq 1 ] || exit 2 ;;
    --editor) [ "$#" -eq 1 ] || exit 2; target=editor; export ZUFE_QUARTO_IMAGE=zufe-quarto:editor ;;
    *) echo 'Usage: .docker/build.cmd [--render]' >&2; exit 2 ;;
esac
cd "$(CDPATH= cd "$(dirname "$0")/.." && pwd)"
command -v docker >/dev/null || { echo 'Docker CLI not found. Install Docker and check PATH.' >&2; exit 1; }
server=$(docker version --format '{{.Server.Os}}/{{.Server.Arch}}') || {
    echo 'Cannot reach Docker. Start Docker Desktop or Docker Engine and check the active context.' >&2
    exit 1
}
platform=${DOCKER_DEFAULT_PLATFORM:-$server}
case "$platform" in
    linux/amd64|linux/arm64) ;;
    *) echo "Unsupported Docker platform: $platform" >&2; exit 1 ;;
esac
if [ "${1:-}" = --render ] && ! docker compose version >/dev/null 2>&1; then
    echo 'Docker Compose is required for --render. Install the Compose plugin and run docker compose version.' >&2
    exit 1
fi
base=$(sed -n 's/^ARG BASE_IMAGE=//p' .docker/Dockerfile.local)
base=${base#ghcr.io/}
case "$base" in
    base|*@sha256:*) ;;
    *) echo 'Dockerfile.local must select the base stage or pin BASE_IMAGE by digest' >&2; exit 1 ;;
esac
digest=${base##*@}
local_base=zufe-quarto-base:local@$digest
if [ "${1:-}" = --editor ]; then
    cached=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$ZUFE_QUARTO_IMAGE" 2>/dev/null) || cached=
    if [ "$cached" = "$platform" ] && docker run --rm --pull never --network none --platform "$platform" \
            --mount "type=bind,source=$PWD/.docker,target=/inputs,readonly" -w /inputs \
            --entrypoint sha256sum "$ZUFE_QUARTO_IMAGE" --check --status "/opt/zufe/inputs-$digest.sha256"; then
        echo "Using verified editor image: $ZUFE_QUARTO_IMAGE"
        exit 0
    fi
    echo 'Editor image missing or build inputs changed. Checking the base image.'
fi
build_runtime() {
    # Use the current daemon, where any verified base is stored.
    unset BUILDX_BUILDER
    docker build --platform "$platform" --target "$target" --build-arg "BASE_REF=$1" \
        --file .docker/Dockerfile.local --tag "${ZUFE_QUARTO_IMAGE:-zufe-quarto:local}" .
    if [ "$2" = --render ]; then
        exec docker compose -f .docker/compose.yaml run --rm render
    fi
}
if [ "$base" = base ]; then
    echo 'Building the bundled Quarto and Typst base from source.'
    build_runtime base "${1:-}"
    exit 0
fi
registries=${ZUFE_BASE_REGISTRY:-$(cat .docker/registries.txt)}
if [ -n "${ZUFE_BASE_REGISTRY:-}" ]; then
    case "$registries" in *[[:space:]]*) echo 'Specify a single registry.' >&2; exit 1 ;; esac
fi
selected=
# The identical digest can be reused regardless of which registry supplied it.
for registry in $registries; do
    case "$registry" in
        ghcr.io|ghcr.nju.edu.cn|m.daocloud.io/ghcr.io) ;;
        *) echo "Unsupported registry: $registry" >&2; exit 1 ;;
    esac
    cached=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$registry/$base" 2>/dev/null) || cached=
    if [ "$cached" = "$platform" ]; then
        selected=$registry/$base
        echo "Using cached base: $registry/$base"
        break
    fi
done
if [ -z "$selected" ]; then
    cached=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$local_base" 2>/dev/null) || cached=
    if [ "$cached" = "$platform" ]; then selected=$local_base; fi
fi
if [ -z "$selected" ]; then
    if [ -z "${ZUFE_BASE_REGISTRY:-}" ] && ! command -v curl >/dev/null; then
        echo 'Install curl for automatic selection or set ZUFE_BASE_REGISTRY.' >&2
        exit 1
    fi
    for registry in $registries; do
        echo "Checking registry endpoint: $registry (6 seconds maximum)"
        probe_exit=0
        status=$(curl --disable --silent --show-error --connect-timeout 6 --max-time 6 \
            --output /dev/null --write-out '%{http_code}' "https://${registry%%/*}/v2/") || probe_exit=$?
        if [ "$probe_exit" != 0 ] || { [ "$status" != 200 ] && [ "$status" != 401 ]; }; then
            echo "Registry probe failed: $registry (curl $probe_exit, HTTP $status)." >&2
            [ -n "${ZUFE_BASE_REGISTRY:-}" ] || continue
            echo 'Trying the explicitly selected registry through Docker.' >&2
        fi
        echo "Pulling pinned base $registry/$base for $platform. Image layers may take several minutes."
        if docker pull --platform "$platform" "$registry/$base"; then
            selected=$registry/$base
            break
        fi
        echo "Docker could not pull the pinned image from $registry." >&2
    done
fi
[ -n "$selected" ] || { echo 'No base image available. Check the Docker proxy or set ZUFE_BASE_REGISTRY.' >&2; exit 1; }
docker tag "$selected" zufe-quarto-base:local
cached=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$local_base" 2>/dev/null) || cached=
if [ "$cached" = "$platform" ]; then
    if [ "$selected" != "$local_base" ]; then docker image rm "$selected"; fi
    selected=$local_base
else
    # Classic image stores may need the pull reference to retain digest evidence.
    echo 'Keeping the registry reference for digest validation on this Docker image store.'
fi
echo 'Using verified base: zufe-quarto-base:local'
build_runtime "$selected" "${1:-}"
