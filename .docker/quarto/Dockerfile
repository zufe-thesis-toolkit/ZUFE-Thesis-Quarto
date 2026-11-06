# syntax=docker/dockerfile:1
ARG TEX_IMAGE=zufe-tex:local
# Keep large tool downloads independent of font-loader changes in TEX_IMAGE.
FROM debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS tools
ARG DEBIAN_SNAPSHOT=20261101T000000Z
RUN printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s/ trixie main\n' "$DEBIAN_SNAPSHOT" > /etc/apt/sources.list \
    && rm /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
ARG TARGETARCH
ARG QUARTO_VERSION=1.10.18
ARG UV_VERSION=0.12.5
RUN case "$TARGETARCH" in \
      amd64) quarto_sha=afad071b5bd22c02f2d300695743189d3650e0537a53073e654b630cff2b0c73; uv_arch=x86_64; uv_sha=68a509da24b06b4223a1c0175fb5eb5bc79342b76cbeff0cfe51ac3f5b17b6b2 ;; \
      arm64) quarto_sha=f6a07df68e25330b5df34f65d3df66bca605acce3b830c593a58e91884d4cf6c; uv_arch=aarch64; uv_sha=9bf43b4d1a07665bf64d4c4e710930b382321a785e0eb10aac07f46471f86a31 ;; \
      *) echo "Unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac \
    && curl -fL --retry 3 -o /tmp/quarto.tar.gz "https://github.com/quarto-dev/quarto-cli/releases/download/v${QUARTO_VERSION}/quarto-${QUARTO_VERSION}-linux-${TARGETARCH}.tar.gz" \
    && echo "$quarto_sha  /tmp/quarto.tar.gz" | sha256sum -c - \
    && mkdir -p /opt/quarto /opt/zufe \
    && tar -xzf /tmp/quarto.tar.gz -C /opt/quarto --strip-components=1 \
    && curl -fL --retry 3 -o /tmp/uv.tar.gz "https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-${uv_arch}-unknown-linux-gnu.tar.gz" \
    && echo "$uv_sha  /tmp/uv.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/uv.tar.gz -C /usr/local/bin --strip-components=1 \
    && printf '{"schema_version":1,"architecture":"%s","quarto":{"version":"%s","sha256":"%s"},"uv":{"version":"%s","sha256":"%s"}}\n' \
       "$TARGETARCH" "$QUARTO_VERSION" "$quarto_sha" "$UV_VERSION" "$uv_sha" > /opt/zufe/tool-downloads.json \
    && rm /tmp/quarto.tar.gz /tmp/uv.tar.gz

FROM ${TEX_IMAGE} AS runtime
ARG TEX_IMAGE
LABEL org.opencontainers.image.base.name=$TEX_IMAGE
COPY --from=tools /opt/quarto /opt/quarto
COPY --from=tools /usr/local/bin/uv /usr/local/bin/uvx /usr/local/bin/
COPY --from=tools /opt/zufe/tool-downloads.json /opt/zufe/tool-downloads.json
ENV PATH=/opt/zufe/venv/bin:/opt/quarto/bin:$PATH \
    UV_PYTHON_DOWNLOADS=never UV_SYSTEM_CERTS=true \
    UV_CACHE_DIR=/tmp/zufe-uv-cache XDG_CACHE_HOME=/tmp/zufe-cache
COPY scripts/verify.py scripts/verify.py.lock /opt/zufe/verification/
RUN apt-get update && apt-get install -y --no-install-recommends git unzip \
    && dpkg-query -W > /opt/zufe/quarto-debian-packages.txt \
    && rm -rf /var/lib/apt/lists/*
# This cache belongs to BuildKit, never the runtime image or a font volume.
RUN --mount=type=cache,id=zufe-verification-uv,target=/tmp/zufe-build-uv-cache,sharing=locked \
    UV_CACHE_DIR=/tmp/zufe-build-uv-cache uv export --offline --script /opt/zufe/verification/verify.py --locked --format requirements.txt -o /tmp/verify-requirements.txt \
    && uv venv --python /usr/bin/python3 /opt/zufe/venv \
    && UV_CACHE_DIR=/tmp/zufe-build-uv-cache uv pip install --link-mode=copy --python /opt/zufe/venv/bin/python --require-hashes -r /tmp/verify-requirements.txt \
    && rm /tmp/verify-requirements.txt \
    && rm -rf /tmp/zufe-uv-cache \
    && quarto --version && uv --version
RUN python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path
import subprocess

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

root = Path('/opt/zufe')
receipt = {
    'schema_version': 1,
    'tex_image': os.environ['TEX_IMAGE'],
    'tex_runtime_sha256': digest(root / 'tex-build.json'),
    'tools': json.loads((root / 'tool-downloads.json').read_text()),
    'verification_lock_sha256': digest(root / 'verification/verify.py.lock'),
    'debian_packages_sha256': digest(root / 'quarto-debian-packages.txt'),
    'versions': {
        tool: subprocess.check_output([tool, '--version'], text=True).strip()
        for tool in ('quarto', 'uv', 'python3', 'xelatex', 'biber')
    },
}
(root / 'quarto-build.json').write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
PY
CMD ["quarto", "render", "index.qmd", "--to", "zufe-thesis-pdf"]
