# syntax=docker/dockerfile:1
# Build a local-only development image; it contains separately licensed fonts.
# Cache tool downloads independently of project code changes.
# Debian trixie-slim, pinned by digest.
FROM debian@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS tools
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

FROM debian@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2 AS runtime
ARG DEBIAN_SNAPSHOT=20261101T000000Z
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8
RUN printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s/ trixie main\ndeb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/%s/ trixie-security main\n' "$DEBIAN_SNAPSHOT" "$DEBIAN_SNAPSHOT" > /etc/apt/sources.list \
    && rm /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates python3 fontconfig poppler-utils \
       cabextract latexmk biber \
       texlive-xetex texlive-lang-chinese texlive-latex-extra \
       texlive-bibtex-extra texlive-science \
    && mkdir -p /opt/zufe /fonts /work \
    && dpkg-query -W > /opt/zufe/debian-packages.txt \
    && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends git unzip \
    && useradd --create-home --shell /bin/bash --uid 1000 vscode \
    && dpkg-query -W > /opt/zufe/debian-packages.txt \
    && rm -rf /var/lib/apt/lists/*
# Only font preparation sources invalidate this layer; document and test edits do not.
ENV PYTHONDONTWRITEBYTECODE=1 ZUFE_FONT_DIR=/fonts
COPY .docker/fonts.conf /etc/fonts/conf.d/99-zufe-fonts.conf
COPY --chmod=755 .docker/fonts/setup.py /opt/zufe/fonts/setup.py
COPY .docker/fonts/sources.json /opt/zufe/fonts/sources.json
COPY _extensions/zufe-thesis/fonts.py /opt/zufe/fonts/fonts.py
RUN python3 /opt/zufe/fonts/setup.py bootstrap >/dev/null \
    && python3 /opt/zufe/fonts/setup.py verify >/dev/null \
    && rm /fonts/.setup.lock \
    && find /fonts -type f -exec chmod 0444 {} + \
    && chmod 0555 /fonts \
    && fc-cache -f /fonts
RUN ln -s /opt/zufe/fonts/setup.py /usr/local/bin/zufe-fonts

COPY --from=tools /opt/quarto /opt/quarto
COPY --from=tools /usr/local/bin/uv /usr/local/bin/uvx /usr/local/bin/
COPY --from=tools /opt/zufe/tool-downloads.json /opt/zufe/tool-downloads.json
ENV PATH=/opt/zufe/venv/bin:/opt/quarto/bin:$PATH \
    UV_PYTHON_DOWNLOADS=never UV_SYSTEM_CERTS=true \
    UV_CACHE_DIR=/tmp/zufe-uv-cache XDG_CACHE_HOME=/tmp/zufe-cache
COPY scripts/verify.py scripts/verify.py.lock /opt/zufe/verification/
RUN --mount=type=cache,id=zufe-verification-uv,target=/tmp/zufe-build-uv-cache,sharing=locked \
    UV_CACHE_DIR=/tmp/zufe-build-uv-cache uv export --offline --script /opt/zufe/verification/verify.py --locked --format requirements.txt -o /tmp/verify-requirements.txt \
    && uv venv --python /usr/bin/python3 /opt/zufe/venv \
    && UV_CACHE_DIR=/tmp/zufe-build-uv-cache uv pip install --link-mode=copy --python /opt/zufe/venv/bin/python --require-hashes -r /tmp/verify-requirements.txt \
    && rm /tmp/verify-requirements.txt \
    && rm -rf /tmp/zufe-uv-cache
COPY LICENSE /opt/zufe/LICENSE
COPY .docker/fonts/README.md /opt/zufe/fonts/README.md
COPY .docker/fonts/licenses/corefonts.txt /opt/zufe/fonts/licenses/corefonts.txt
COPY --chmod=755 .docker/zufe-run /usr/local/bin/zufe-run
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
paths += [Path('/etc/fonts/conf.d/99-zufe-fonts.conf'), Path('/usr/local/bin/zufe-run'),
          Path('/usr/local/bin/zufe-fonts')]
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
WORKDIR /work
ENTRYPOINT ["zufe-run"]
CMD ["quarto", "render", "index.qmd", "--to", "zufe-thesis-pdf"]
