"""Install a checksum-verified TinyTeX bundle into a disposable GitHub runner.

This bootstrap deliberately refuses local execution. It does not modify the
developer's TeX installation or install anything when a Quarto extension is added.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile


VERSION = "v2026.10"
BUNDLES = {
    "Linux": (
        "TinyTeX-linux-x86_64-v2026.10.tar.xz",
        "54fec1c79ab437d2d52e2f918bdb738c85779d654a93e62cc44f022e227692b5",
    ),
    "Darwin": (
        "TinyTeX-darwin-v2026.10.tar.xz",
        "9962e445b56f06feb2c28f73561e523e89d550e98abf910ba60b0ffb3856921f",
    ),
    "Windows": (
        "TinyTeX-v2026.10.zip",
        "dc1d6e63b21af62130ede1dcc4113bffdc184544690a23e3f489d75340f4ff61",
    ),
}
PACKAGES = (
    "ctex", "xecjk", "fandol", "fontspec", "tex-gyre", "biber", "biblatex",
    "biblatex-gb7714-2015", "titlesec", "setspace", "fancyhdr", "pdfpages",
    "booktabs", "multirow", "caption", "pgf", "algorithms", "algorithmicx",
    "float", "lipsum", "listings", "tools", "bookmark", "xurl", "fvextra",
    "framed", "upquote", "unicode-math", "lualatex-math", "footnotehyper",
)


def main() -> None:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("This script only runs in a disposable GitHub Actions runner.")
    filename, expected_digest = BUNDLES[platform.system()]
    destination = Path(os.environ["RUNNER_TEMP"]) / f"zufe-tex-{VERSION}"
    destination.mkdir()
    archive = destination / filename
    url = f"https://github.com/rstudio/tinytex-releases/releases/download/{VERSION}/{filename}"
    print(f"Downloading {url}", flush=True)
    with urllib.request.urlopen(url, timeout=120) as response, archive.open("wb") as output:
        shutil.copyfileobj(response, output)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != expected_digest:
        raise RuntimeError(f"TinyTeX checksum mismatch: {digest}")
    if filename.endswith(".zip"):
        with zipfile.ZipFile(archive) as package:
            package.extractall(destination)
    else:
        with tarfile.open(archive) as package:
            package.extractall(destination, filter="data")
    executable = "tlmgr.bat" if platform.system() == "Windows" else "tlmgr"
    candidates = [path for path in destination.rglob(executable) if "bin" in path.parts]
    if len(candidates) != 1:
        raise RuntimeError(f"Could not locate unique TinyTeX binaries: {candidates}")
    bin_dir = candidates[0].parent
    environment = {**os.environ, "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]}
    for arguments in (
        ["option", "repository", "https://mirrors.mit.edu/CTAN/systems/texlive/tlnet/"],
        ["update", "--self"],
        ["install", *PACKAGES],
        ["postaction", "install", "script", "xetex"],
    ):
        subprocess.run([str(candidates[0]), *arguments], env=environment, check=True, timeout=900)
    inventory = destination / "installed-packages.txt"
    result = subprocess.run(
        [str(candidates[0]), "list", "--only-installed"], env=environment, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    inventory.write_text(result.stdout, encoding="utf-8")
    with Path(os.environ["GITHUB_PATH"]).open("a", encoding="utf-8") as stream:
        stream.write(str(bin_dir) + "\n")
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as stream:
        stream.write(f"ZUFE_TEX_BUNDLE=TinyTeX {VERSION}\n")
        stream.write(f"ZUFE_TEX_PACKAGE_INVENTORY={inventory}\n")
        stream.write(f"TEXMFHOME={destination / 'empty-user-texmf'}\n")
    print(f"Installed checksum-verified TinyTeX {VERSION}: {bin_dir}", flush=True)


if __name__ == "__main__":
    main()
