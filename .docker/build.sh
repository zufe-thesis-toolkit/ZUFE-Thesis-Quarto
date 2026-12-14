#!/bin/sh
# Registry selection runs before Docker resolves FROM; no host Python is needed.
set -eu
set -f
trap 'exit 130' INT
trap 'exit 143' TERM
case "${1:-}" in
    '') [ "$#" -eq 0 ] || exit 2 ;;
    --render) [ "$#" -eq 1 ] || exit 2 ;;
    --editor) [ "$#" -eq 1 ] || exit 2; export ZUFE_QUARTO_IMAGE=zufe-quarto:local ;;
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
case "$base" in
    *@sha256:*) ;;
    *) echo 'Dockerfile.local must pin BASE_IMAGE by digest' >&2; exit 1 ;;
esac
digest=${base##*@}
local_base=zufe-quarto-base:local@$digest
registries=${ZUFE_BASE_REGISTRY:-$(cat .docker/registries.txt)}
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
    command -v curl >/dev/null || { echo 'Install curl to probe image registries' >&2; exit 1; }
    for registry in $registries; do
        echo "Probing $registry (6 seconds maximum)"
        if status=$(curl --disable --silent --show-error --connect-timeout 6 --max-time 6 \
                --output /dev/null --write-out '%{http_code}' "https://${registry%%/*}/v2/"); then
            case "$status" in
                200|401)
                    # Only the small probe is timed. A full pull may take minutes.
                    if docker pull --platform "$platform" "$registry/$base"; then
                        selected=$registry/$base
                        break
                    fi ;;
            esac
        fi
        echo "Registry unavailable: $registry; trying the next entry" >&2
    done
fi
[ -n "$selected" ] || { echo 'No base-image registry is available' >&2; exit 1; }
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
# Keep the build on the current daemon, where the verified base is stored.
unset BUILDX_BUILDER
docker build --platform "$platform" --build-arg "BASE_REF=$selected" \
    --file .docker/Dockerfile.local --tag "${ZUFE_QUARTO_IMAGE:-zufe-quarto:local}" .
if [ "${1:-}" = --render ]; then
    exec docker compose -f .docker/compose.yaml run --rm render
fi
