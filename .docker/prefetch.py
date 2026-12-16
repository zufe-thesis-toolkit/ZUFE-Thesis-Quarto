"""Fetch optional editor tools for the local image, alongside the fonts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile

from fonts.setup import download

SERVERS = {
    "amd64": ("x86_64", 32971580, "579f2c647097190906b0bc2a4b6b118331bf461addcb644676fc1d6e0571f7c6"),
    "arm64": ("aarch64", 30311241, "c08dae2d3eb82259e110024083a45e56e8535abe02603ad5414a30b0acb4f597"),
}


def fetch(name, release, size, digest):
    url = "https://github.com/" + release
    target = Path("/editor") / name
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / url.split("/")[-1]
        try:
            download({"filename": archive.name, "url": url, "fallback_url": f"https://ghfast.top/{url}",
                      "bytes": size, "sha256": digest}, archive)
        except OSError as error:
            print(f"Skipping optional {name}: {error}", file=sys.stderr)
            return
        if name == "tinymist":
            subprocess.run(["tar", "-xzf", archive, "--strip-components=1", "-C", target.parent], check=True)
        else:
            archive.replace(target)


if __name__ == "__main__":
    arch, size, digest = SERVERS[sys.argv[1]]
    Path("/editor").mkdir()
    with ThreadPoolExecutor(max_workers=2) as pool:
        vsix = pool.submit(fetch, "quarto.vsix", "quarto-dev/quarto/releases/download/v1.141.0-vsix/quarto-1.141.0.vsix",
                           11819509, "27f89c2effad758f22fff05b1d3ffd21d977567e830cfff1d4e8bb3b05e8e4db")
        fetch("tinymist", f"Myriad-Dreamin/tinymist/releases/download/v0.15.14/tinymist-{arch}-unknown-linux-gnu.tar.gz",
              size, digest)
        vsix.result()
