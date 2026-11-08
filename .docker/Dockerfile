# Build a local-only development image; it contains separately licensed fonts.
# Cache tool downloads independently of project code changes.
# Debian trixie-slim, pinned by digest.
FROM debian@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS tools
ARG DEBIAN_SNAPSHOT=20261101T000000Z
RUN printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s/ trixie main\n' "$DEBIAN_SNAPSHOT" > /etc/apt/sources.list \
    && rm /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates aria2 \
    && rm -rf /var/lib/apt/lists/*
ARG TARGETARCH
ARG QUARTO_VERSION=1.10.18
ARG UV_VERSION=0.12.5
RUN case "$TARGETARCH" in \
      amd64) quarto_sha=afad071b5bd22c02f2d300695743189d3650e0537a53073e654b630cff2b0c73; uv_arch=x86_64; uv_sha=68a509da24b06b4223a1c0175fb5eb5bc79342b76cbeff0cfe51ac3f5b17b6b2 ;; \
      arm64) quarto_sha=f6a07df68e25330b5df34f65d3df66bca605acce3b830c593a58e91884d4cf6c; uv_arch=aarch64; uv_sha=9bf43b4d1a07665bf64d4c4e710930b382321a785e0eb10aac07f46471f86a31 ;; \
      *) echo "Unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac \
    && set -- --no-conf=true -x4 -s4 -k5M --max-tries=4 --retry-wait=2 \
       --console-log-level=warn --summary-interval=0 --dir=/tmp \
    && aria2c "$@" --out=quarto.tar.gz "https://github.com/quarto-dev/quarto-cli/releases/download/v${QUARTO_VERSION}/quarto-${QUARTO_VERSION}-linux-${TARGETARCH}.tar.gz" \
    && echo "$quarto_sha  /tmp/quarto.tar.gz" | sha256sum -c - \
    && mkdir -p /opt/quarto /opt/zufe \
    && tar -xzf /tmp/quarto.tar.gz -C /opt/quarto --strip-components=1 \
    && aria2c "$@" --out=uv.tar.gz "https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-${uv_arch}-unknown-linux-gnu.tar.gz" \
    && echo "$uv_sha  /tmp/uv.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/uv.tar.gz -C /usr/local/bin --strip-components=1 \
    && printf '{"schema_version":1,"architecture":"%s","quarto":{"version":"%s","sha256":"%s"},"uv":{"version":"%s","sha256":"%s"}}\n' \
       "$TARGETARCH" "$QUARTO_VERSION" "$quarto_sha" "$UV_VERSION" "$uv_sha" > /opt/zufe/tool-downloads.json \
    && rm /tmp/quarto.tar.gz /tmp/uv.tar.gz

FROM debian@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS base
ARG DEBIAN_SNAPSHOT=20261101T000000Z
ARG TARGETARCH
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8
# 列出完整下载清单，逐包校验缓存，只并行下载缺失或损坏的包。
RUN --mount=type=cache,id=zufe-apt-archives-${TARGETARCH}-${DEBIAN_SNAPSHOT},target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=zufe-apt-lists-${TARGETARCH}-${DEBIAN_SNAPSHOT},target=/var/lib/apt/lists,sharing=locked \
    printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s/ trixie main\ndeb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/%s/ trixie-security main\n' "$DEBIAN_SNAPSHOT" "$DEBIAN_SNAPSHOT" > /etc/apt/sources.list \
    && rm /etc/apt/sources.list.d/debian.sources \
    && rm /etc/apt/apt.conf.d/docker-clean \
    && printf 'Binary::apt::APT::Keep-Downloaded-Packages "true";\n' > /etc/apt/apt.conf.d/keep-cache \
    && apt-get update \
    && set -- \
       ca-certificates python3 fontconfig poppler-utils git unzip \
       cabextract latexmk biber \
       texlive-xetex texlive-lang-chinese texlive-latex-extra \
       texlive-bibtex-extra texlive-science \
    && mkdir -p /var/cache/apt/archives/partial /tmp/zufe-apt-empty/partial \
    && chown _apt:root /var/cache/apt/archives/partial \
    && apt-get -o Acquire::ForceHash=SHA256 -o Dir::Cache::archives=/tmp/zufe-apt-empty \
       --print-uris --download-only --no-install-recommends -y install "$@" > /tmp/zufe-apt-uris \
    && awk '/^\047/ { if (NF != 4 || $4 !~ /^SHA256:[0-9a-f]{64}$/ || $2 ~ /\//) exit 1; print substr($1, 2, length($1)-2), $2, $4 }' \
       /tmp/zufe-apt-uris > /tmp/zufe-apt-downloads \
    && xargs -r -n3 -P4 sh -c 'file="/var/cache/apt/archives/$2"; partial="/var/cache/apt/archives/partial/$2"; \
       printf "%s  %s\n" "${3#SHA256:}" "$file" | sha256sum --check --status 2>/dev/null || \
       { rm -f "$file" "$partial"; /usr/lib/apt/apt-helper -o Acquire::Retries=3 download-file "$1" "$partial" "$3" \
         && mv "$partial" "$file" && chown root:root "$file"; }' \
       -- < /tmp/zufe-apt-downloads \
    && apt-get install -y --no-install-recommends "$@" \
    && rm -rf /tmp/zufe-apt-empty /tmp/zufe-apt-uris /tmp/zufe-apt-downloads \
    && mkdir -p /opt/zufe /fonts /work \
    && useradd --create-home --shell /bin/bash --uid 1000 vscode \
    && dpkg-query -W > /opt/zufe/debian-packages.txt
ENV PYTHONDONTWRITEBYTECODE=1
COPY --from=tools /opt/quarto /opt/quarto
COPY --from=tools /usr/local/bin/uv /usr/local/bin/uvx /usr/local/bin/
COPY --from=tools /opt/zufe/tool-downloads.json /opt/zufe/tool-downloads.json
ENV PATH=/opt/zufe/venv/bin:/opt/quarto/bin:$PATH \
    UV_PYTHON_DOWNLOADS=never UV_SYSTEM_CERTS=true \
    UV_CACHE_DIR=/tmp/zufe-uv-cache XDG_CACHE_HOME=/tmp/zufe-cache
RUN --mount=type=bind,source=scripts,target=/opt/zufe/verification,readonly \
    --mount=type=cache,id=zufe-verification-uv-${TARGETARCH},target=/tmp/zufe-build-uv-cache,sharing=locked \
    UV_CACHE_DIR=/tmp/zufe-build-uv-cache uv export --offline --script /opt/zufe/verification/verify.py --locked --format requirements.txt -o /tmp/verify-requirements.txt \
    && uv venv --python /usr/bin/python3 /opt/zufe/venv \
    && UV_CACHE_DIR=/tmp/zufe-build-uv-cache uv pip install --link-mode=copy --python /opt/zufe/venv/bin/python --require-hashes -r /tmp/verify-requirements.txt \
    && rm /tmp/verify-requirements.txt \
    && rm -rf /tmp/zufe-uv-cache
COPY LICENSE /opt/zufe/LICENSE
LABEL org.opencontainers.image.source="https://github.com/SeraphinaGlacia/ZUFE-Thesis-Quarto" \
      org.opencontainers.image.title="ZUFE Quarto base" \
      org.opencontainers.image.description="Quarto and TeX tools; project-specific fonts are installed locally."
USER vscode
WORKDIR /work
CMD ["quarto", "render", "index.qmd", "--to", "zufe-thesis-pdf"]

# 字体阶段留在本机构建，字体来源变化不再重装验证依赖。
FROM base AS runtime
USER root
COPY scripts/verify.py scripts/verify.py.lock /opt/zufe/verification/
COPY .docker/fonts.conf /etc/fonts/conf.d/99-zufe-fonts.conf
COPY .docker/fonts/sources.json /opt/zufe/fonts/sources.json
RUN --mount=type=bind,source=.docker/fonts/setup.py,target=/tmp/zufe-font-setup.py,readonly \
    python3 /tmp/zufe-font-setup.py --sources /opt/zufe/fonts/sources.json --destination /fonts \
    && chmod 0555 /fonts \
    && fc-cache -f /fonts
COPY .docker/fonts/README.md /opt/zufe/fonts/README.md
COPY .docker/fonts/licenses/corefonts.txt /opt/zufe/fonts/licenses/corefonts.txt
COPY .docker/Dockerfile /opt/zufe/Dockerfile
RUN python3 - <<'PYBUILD'
import hashlib
import json
import pathlib
import subprocess

Path = pathlib.Path
root = Path('/opt/zufe')
paths = [root / name for name in ('Dockerfile', 'debian-packages.txt', 'tool-downloads.json',
                                  'verification/verify.py', 'verification/verify.py.lock')]
paths.append(Path('/etc/fonts/conf.d/99-zufe-fonts.conf'))
paths.extend(path for folder in (root / 'fonts', Path('/fonts'))
             for path in folder.rglob('*') if path.is_file() and '__pycache__' not in path.parts)
receipt = {
    'schema_version': 1,
    'files_sha256': {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in sorted(paths)},
    'tools': json.loads((root / 'tool-downloads.json').read_text()),
    'versions': {tool: subprocess.check_output([tool, '--version'], text=True).strip()
                 for tool in ('quarto', 'uv', 'python3', 'xelatex', 'biber')},
}
(root / 'runtime.json').write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
PYBUILD
USER vscode
