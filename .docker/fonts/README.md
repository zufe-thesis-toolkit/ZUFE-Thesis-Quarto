# Build-time fonts

The Dockerfile installs and verifies nine original Chinese/Times faces in `/fonts`.
[Sources](sources.json) pin each download by URL, size and SHA-256. Unchanged builds
reuse the font layer; runtime `zufe-fonts status` / `zufe-fonts verify` never download.
The image and exported build caches contain fonts and must not be published.
See [dependencies and font-use limits](../../docs/dependency.md#字体与许可).

## License notice

The historical Times package's [complete EULA](licenses/corefonts.txt) was extracted
without running the installer and converted from Windows-1252 to UTF-8, preserving
CRLF. The stored text is 4,904 bytes, SHA-256
`6ebc0ed237c74c98f10f5257b749b76caf0422481674ad86a64807570ba08355`;
the original archive hash is in `sources.json`. It does not cover Chinese fonts or
newer Office Times versions.
