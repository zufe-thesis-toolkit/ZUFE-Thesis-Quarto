# Build-time fonts

The local Dockerfile installs nine original Chinese/Times faces in `/fonts`: 60,061,768 bytes
from the fixed [sources](sources.json), checked by size, SHA-256 and `fc-scan`.
It also copies four Latin Modern faces (Math, Sans 10, Mono 9 and 12) from
Debian's `fonts-lmodern` package so Typst can use just `/fonts`.
Unchanged builds reuse the font layer. LiSu alternates between GitHub Raw and GHFast
for up to two rounds after network errors or incomplete transfers. The four attempts
share a 240-second budget. Other downloads use their original URL up to three times.
Both routes require the same size, SHA-256 and PostScript name. A checksum mismatch
or local file error stops the download without retrying or switching hosts.
The local image and its exported build caches contain fonts and must not be published.
Automatic installation is only for personal study of environment setup. For regular writing,
we strongly recommend the native workflow with manually installed fonts licensed for that environment.
Neither study use nor download integrity establishes additional usage rights.

## License notice

The historical Times package's [complete EULA](licenses/corefonts.txt) was extracted
without running the installer and converted from Windows-1252 to UTF-8, preserving
CRLF. The stored text is 4,904 bytes, SHA-256
`6ebc0ed237c74c98f10f5257b749b76caf0422481674ad86a64807570ba08355`;
the original archive hash is in `sources.json`. It does not cover Chinese fonts or
newer Office Times versions.
