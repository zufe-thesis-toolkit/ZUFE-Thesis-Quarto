# Historical Core Fonts license evidence

`corefonts.txt` is the full Microsoft EULA embedded in the verified `times32.exe`
package. It is a third-party license notice, not part of this project's AGPL
license and not a license for the five Chinese fonts.

Verified on 2026-11-07:

| Item | Value |
| --- | --- |
| Package URL | <https://downloads.sourceforge.net/corefonts/times32.exe> |
| Package size | 661728 bytes |
| Package SHA-256 | `db56595ec6ef5d3de5c24994f001f03b2a13e37cee27bc25c58f6f43e8f807ab` |
| EULA offset in package | 652590 bytes, zero based |
| Original EULA size | 4898 bytes, ending immediately before the next NUL byte |
| Original EULA SHA-256 | `8e278bcb0709428a370324caa021f85b1a1384344f8c98efa5387b16218e4ec3` |
| Stored text encoding | UTF-8 converted from Windows-1252; original CRLF line endings preserved |
| Stored text size | 4904 bytes |
| Stored text SHA-256 | `6ebc0ed237c74c98f10f5257b749b76caf0422481674ad86a64807570ba08355` |

Extraction did not execute the installer or change any fonts. After checking the
package size and SHA-256, the extraction located the ASCII heading
`END-USER LICENSE AGREEMENT FOR MICROSOFT SOFTWARE`, read through the byte before
the next NUL, decoded Windows-1252 and encoded UTF-8. The complete notice includes
the final Microsoft postal address. No preface was inserted into the license.

The archive members are `fontinst.inf`, `Times.TTF`, `Timesbd.TTF`, `Timesbi.TTF`,
`Timesi.TTF` and `FONTINST.EXE`. The EULA is in the self-extracting executable's
outer data, not a separate CAB member. Consequently, the installer's optional
copying of `licen.txt` or `readme.txt` does not preserve a notice from this package.
The public TeX image instead includes this extracted notice at
`/opt/zufe/fonts/licenses/corefonts.txt`; no font files are added to that image.

The package's EULA grants unlimited installation and use, without a Windows-only
condition. It also restricts renaming, editing and derivative works (except
document-embedding subsets), and puts conditions on redistribution, including
complete copies, notices, the EULA and restrictions on distribution for profit.
These terms apply to this historical package, not modern Office Times releases.
This finding does not settle the Chinese font licensing gaps documented in
[`docs/font-licensing-review.md`](../../../docs/font-licensing-review.md).

For comparison, the Core Fonts project preserves the
[historical Microsoft EULA](https://corefonts.sourceforge.net/eula.htm) and
[Microsoft FAQ](https://corefonts.sourceforge.net/faq8.htm). These are archived
copies hosted by the project, not current pages on Microsoft's website.
