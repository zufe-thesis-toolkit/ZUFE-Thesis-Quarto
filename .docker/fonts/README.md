# Build-time fonts

Docker checks the [downloaded fonts](sources.json) by size, SHA-256 and PostScript name.
Debian supplies Latin Modern Math, Sans and Mono. Never publish local images or build
caches containing project fonts.

Automatic installation is for personal study of the build environment. For regular
writing, use fonts licensed for your environment. Download checks grant no usage rights.

## License notice

The [original Times package EULA](licenses/corefonts.txt) covers neither Chinese fonts
nor newer Office Times versions.
