# Runtime font acquisition

Public images contain this code and TeX Live's Latin Modern, with no Microsoft
font binaries. `bootstrap` prepares all nine original faces in the private
runtime volume `/fonts`; no local font installation is required.

```sh
python3 /opt/zufe/fonts/setup.py --cache /fonts bootstrap
python3 /opt/zufe/fonts/setup.py --cache /fonts verify
```

The Compose `render` service waits for automatic font preparation. A complete,
verified cache needs no network or writes, including when mounted read-only.
An incomplete cache acquires only missing source groups. Modified cached fonts
fail verification instead of being silently replaced. Changing the default
source manifest does not upgrade an existing complete cache.

## Fixed sources: about 60.1 MB

[sources.json](sources.json) records fixed URLs, complete payload SHA-256 hashes,
byte sizes, versions, PostScript identities and source provenance.

| Faces | Remote source | Bytes |
| --- | --- | ---: |
| SimSun 5.23;O365 | Microsoft Office Cloud Fonts, individual TrueType file | 18,058,324 |
| SimHei 5.03 | Microsoft Windows font streaming, individual TrueType file | 9,753,284 |
| KaiTi 5.01 | Microsoft Windows font streaming, individual TrueType file | 11,787,224 |
| FangSong 5.01 | Microsoft Windows font streaming, individual TrueType file | 10,578,048 |
| LiSu | Existing project source `wuhongyi/fonts`, commit `e8383f638f73a30263ad48511b13f10fb468bdc1` | 9,223,160 |
| Times New Roman regular, bold, italic, bold italic | Microsoft corefonts `times32.exe`, SourceForge | 661,728 |

The complete default download is **60,061,768 bytes** (60.1 MB; 57.3 MiB).
The four Microsoft font payloads were downloaded and their internal identities
verified. Their source catalog and official documentation pointers are recorded
in the manifest; bootstrap uses fixed file URLs without downloading catalogs.
No Windows installation ISO, FOD archive, WIM extraction, FUSE, elevated
container privileges or running Windows system is needed. Runtime dependencies
are Python 3.10+ and `cabextract` for the Times package only.

The service's Content-Disposition names are numeric font IDs, recorded as
`service_filename`. The four files are saved under conventional `sim*.ttf`
names fixed in the source manifest, without modifying any bytes or internal
font names. Imported local fonts and fonts extracted from the Times package
retain their original basenames and case through import and TeX staging.
The Times archive and payload checksums also match Debian's
[msttcorefonts archive checksums](https://sources.debian.org/src/msttcorefonts/3.8.1/cabfiles.sha256sums/)
and [installer](https://sources.debian.org/src/msttcorefonts/3.8.1/update-ms-fonts/).

Downloads retry up to three times, then retain their `.part` files for HTTP Range
continuation. Progress is reported about every 15 seconds. Completed downloads
must match both size and SHA-256 before import. A server ignoring Range causes
a safe restart. Successfully imported downloads are removed by default.

```sh
python3 /opt/zufe/fonts/setup.py --cache /fonts bootstrap \
  --media-cache /media-cache --keep-media
```

The source cache defaults to `/fonts/.media`. Direct font downloads use
non-font `.download` suffixes so resolvers cannot accidentally select them.
Font acquisition and imports serialize writes using a process lock. A validated
transaction journal recovers interrupted font commits on the next bootstrap;
unrecognized files remain errors.

## Licensing and reproducibility limits

The tool reads publicly available files without accepting click-through terms.
`license_status: not-verified` remains explicit: a successful download or hash
check does not establish independent Linux/container usage or redistribution
rights. [Microsoft's Office page](https://support.microsoft.com/en-us/office/fonts/cloud-fonts-in-office)
describes cloud fonts for Office applications and Microsoft 365 subscribers;
[Microsoft's Windows endpoint documentation](https://learn.microsoft.com/en-us/windows/privacy/manage-windows-1809-endpoints#font-streaming)
establishes the streaming source, not a broader license. Read the
[font FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq) for the
distinction between document output, embedding and font redistribution.
LiSu remains the existing third-party repository source with unverified
licensing. Do not publish private font volumes or downloaded payloads.

The public TeX image includes the historical Times package's
[EULA](licenses/corefonts.txt) at `/opt/zufe/fonts/licenses/corefonts.txt`.
[Extraction evidence](licenses/README.md) records the package and notice hashes.
That notice is part of the EXE shell, not an extracted CAB member; it is not
added to the font volume. Its terms do not cover modern Office Times releases
or the five Chinese fonts. The Times package is older than modern Office
releases; matching PostScript identities alone does not establish equivalent
metrics across versions.

The new SimSun 5.23;O365 file retains all 28,806 Unicode mappings in the
previously tested Windows ISO SimSun 5.21 and adds 43 mappings. Decomposed
outlines and horizontal/vertical metrics are identical for every shared
codepoint. SimHei, KaiTi and FangSong retain all 28,522 mappings and the complete
glyph/metrics/layout table bytes of the former Windows FOD files; metadata,
signatures and cmap organization differ. These semantic comparisons do not
replace full-document PDF regression. Retain a verified font cache snapshot
when reproducing an earlier render.

`manifest.json` records each face's actual filename, SHA-256, internal
PostScript name, TTC face index and provenance. Verification rejects changed
bytes, wrong identities, symlinks and unrecorded font files. It can also enforce
an exact previously recorded snapshot:

```sh
python3 /opt/zufe/fonts/setup.py --cache /fonts status
python3 /opt/zufe/fonts/setup.py --cache /fonts verify \
  --expect-manifest-sha256 YOUR_PREVIOUSLY_RECORDED_MANIFEST_SHA256
```

Run acquisition and rendering sequentially; rendering can use a read-only font
volume. These checks establish integrity, not font rights.

## Diagnostic commands and offline tests

Bootstrap is the default. A directory import and the standalone Times installer
remain available for diagnostics; Windows media extraction is no longer part
of this tool.

```sh
python3 /opt/zufe/fonts/setup.py --cache /fonts import /input
python3 /opt/zufe/fonts/setup.py --cache /fonts corefonts
python3 /opt/zufe/fonts/setup.py --cache /fonts corefonts --archive /media/times32.exe
python3 .docker/fonts/test_setup.py
```

`corefonts --accept-license` records the caller's statement without granting
rights; bootstrap does not set it. The offline tests use synthetic fonts and
an uncompressed cabinet. They cover all nine faces through the download/import
flow, preserved filenames, invalid hashes, HTTP Range/retry behavior, Microsoft
host/HTTPS checks, unchanged complete-cache reuse, transaction recovery,
concurrent mutation serialization, and path/symlink safety. They require no
real font downloads; the all-nine test uses `cabextract`.
