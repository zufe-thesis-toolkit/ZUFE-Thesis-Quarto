# Runtime fonts

The image contains this tool and TeX Live fonts. The nine original Chinese/Times
faces are downloaded at runtime into `/fonts`, never bundled with the image.
[Sources](sources.json) pin six downloads totaling **60,061,768 bytes** by URL,
size and SHA-256. [Font identities](../../_extensions/zufe-thesis/fonts.py) are
shared with the extension; no separate font lockfile is needed.

```sh
zufe-fonts bootstrap
zufe-fonts status
zufe-fonts verify
zufe-fonts verify --expect-manifest-sha256 SAVED_MANIFEST_SHA256
```

## Cache behavior

- `bootstrap` fetches only missing groups, preserving complete existing caches.
- Downloads retry and resume through HTTP Range; complete size and hash must match.
- The Times archive is extracted with `cabextract`; its four payloads are also hashed.
- Original font bytes and extracted basenames are preserved. Microsoft streaming
  files use the conventional names recorded in `sources.json`.
- A process lock and validated journal make interrupted commits recoverable.
- `verify` checks recorded bytes, PostScript identities and TTC indices, rejecting
  symlinks and unrecorded fonts. Complete caches work read-only and offline.
- Successful downloads are removed; font files and `manifest.json` remain in the
  private volume. Source changes do not automatically upgrade an existing cache.

## License notice

Public availability and integrity checks do not establish font-use rights; see
[the font guide](../../docs/font.md#使用许可). The historical Times package's
[complete EULA](licenses/corefonts.txt) is retained in the image. It was extracted
without executing the installer, then converted from Windows-1252 to UTF-8 with
CRLF preserved. The stored notice is 4,904 bytes, SHA-256
`6ebc0ed237c74c98f10f5257b749b76caf0422481674ad86a64807570ba08355`.
It does not cover the Chinese fonts or newer Office Times versions.

## Offline tests

```sh
python3 .docker/fonts/test_setup.py
```

Tests use synthetic fonts and a small cabinet; no real fonts are downloaded.
