# syntax=docker/dockerfile:1
FROM debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2
ARG DEBIAN_SNAPSHOT=20261101T000000Z
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8
RUN printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s/ trixie main\ndeb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/%s/ trixie-security main\n' "$DEBIAN_SNAPSHOT" "$DEBIAN_SNAPSHOT" > /etc/apt/sources.list \
    && rm /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates curl git python3 fontconfig poppler-utils \
       cabextract latexmk biber \
       texlive-xetex texlive-lang-chinese texlive-latex-extra \
       texlive-bibtex-extra texlive-science \
    && mkdir -p /opt/zufe /fonts /work \
    && dpkg-query -W > /opt/zufe/debian-packages.txt \
    && rm -rf /var/lib/apt/lists/*
COPY .docker/tex/fonts.conf /etc/fonts/conf.d/99-zufe-fonts.conf
COPY LICENSE /opt/zufe/LICENSE
COPY .docker/fonts/setup.py .docker/fonts/sources.json .docker/fonts/README.md /opt/zufe/fonts/
COPY .docker/fonts/licenses/corefonts.txt /opt/zufe/fonts/licenses/corefonts.txt
COPY _extensions/zufe-thesis/font_lock.py _extensions/zufe-thesis/fonts.lock.json /opt/zufe/fonts/
COPY .docker/tex/zufe-fonts /usr/local/bin/zufe-fonts
COPY --chmod=755 .docker/tex/zufe-run /usr/local/bin/zufe-run
COPY .docker/tex/Dockerfile /opt/zufe/tex.Dockerfile
RUN python3 - <<'PY'
import hashlib
import json
from pathlib import Path
import subprocess

paths = [Path('/opt/zufe/tex.Dockerfile'), Path('/opt/zufe/debian-packages.txt'),
         Path('/etc/fonts/conf.d/99-zufe-fonts.conf'),
         Path('/usr/local/bin/zufe-run'), Path('/usr/local/bin/zufe-fonts')]
paths.extend(path for path in Path('/opt/zufe/fonts').rglob('*') if path.is_file())
receipt = {
    'schema_version': 1,
    'files_sha256': {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in sorted(paths)},
    'versions': {tool: subprocess.check_output([tool, '--version'], text=True).strip()
                 for tool in ('xelatex', 'biber', 'python3')},
}
Path('/opt/zufe/tex-build.json').write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
PY
ENV ZUFE_FONT_DIR=/fonts
WORKDIR /work
ENTRYPOINT ["zufe-run"]
CMD ["latexmk", "-pdfxe", "-interaction=nonstopmode", "-halt-on-error", "main.tex"]
