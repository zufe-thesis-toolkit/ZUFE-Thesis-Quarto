#!/usr/bin/env python3
"""Compare the recorded adaptation with GitHub's latest stable upstream release.

Exit 0 means aligned, 1 means a different stable release needs review, and 2
means the comparison could not be completed. This script never changes files
except the optional GitHub Actions job summary, and never updates the adapter.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

DEFAULT_MANIFEST = Path(__file__).resolve().parents[1] / "_extensions/zufe-thesis/upstream.json"
TAG_PATTERN = r"[A-Za-z0-9][A-Za-z0-9._+-]*"


class CheckError(Exception):
    """The baseline or GitHub response does not permit a reliable comparison."""


@dataclass(frozen=True)
class UpstreamVersion:
    """Pinned release and resolved source commit used by the adapter."""

    repository: str
    tag: str
    commit: str


def read_baseline(path: Path) -> UpstreamVersion:
    """Read and validate the repository, release tag and resolved commit.

    Raises:
        CheckError: The manifest is missing, unreadable or malformed.
    """
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise CheckError(f"Cannot read upstream manifest: {error}") from error
    patterns = {
        "repository": r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",
        "tag": TAG_PATTERN,
        "commit": r"[0-9a-f]{40}",
    }
    for field, pattern in patterns.items():
        value = payload.get(field) if isinstance(payload, dict) else None
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise CheckError(f"Invalid upstream manifest field: {field}")
    return UpstreamVersion(payload["repository"], payload["tag"], payload["commit"])


def fetch_latest_tag(repository: str) -> str:
    """Read GitHub's latest non-draft, non-prerelease release with a 15s timeout.

    Uses GH_TOKEN or GITHUB_TOKEN when available, otherwise an anonymous request.

    Raises:
        CheckError: GitHub cannot be reached or returns an invalid stable release.
    """
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ZUFE-Thesis-Quarto-upstream-check",
    }
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"https://api.github.com/repos/{repository}/releases/latest", headers=headers)
    try:
        with urlopen(request, timeout=15) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise CheckError(f"GitHub API returned HTTP {error.code}; release status is unknown.") from error
    except (URLError, TimeoutError, OSError) as error:
        raise CheckError(f"GitHub API request failed: {error}") from error
    except (UnicodeError, json.JSONDecodeError) as error:
        raise CheckError("GitHub API did not return valid release JSON.") from error
    if not isinstance(payload, dict) or payload.get("draft") is not False or payload.get("prerelease") is not False:
        raise CheckError("GitHub API did not return a stable published release.")
    tag = payload.get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(TAG_PATTERN, tag):
        raise CheckError("GitHub API returned an invalid release tag.")
    return tag


def main(argv: list[str] | None = None) -> int:
    """Print the comparison and append it to the Actions summary, when requested."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args(argv)
    try:
        baseline = read_baseline(args.manifest)
        latest_tag = fetch_latest_tag(baseline.repository)
        release_url = f"https://github.com/{baseline.repository}/releases/tag/{quote(latest_tag, safe='')}"
        if latest_tag == baseline.tag:
            status = 0
            result = f"Aligned: the recorded upstream release is still {latest_tag}."
        else:
            status = 1
            result = f"Review required: recorded {baseline.tag}, latest stable release {latest_tag}."
        report = (
            f"## Upstream release check\n\n{result}\n\n"
            f"- Recorded commit: `{baseline.commit}`\n"
            f"- Latest release: [{latest_tag}]({release_url})\n\n"
            "Version tracking does not certify layout equivalence. Review the source changes, "
            "preserve the exceptions in `upstream.json`, and validate rendered PDFs before updating the baseline.\n"
        )
    except CheckError as error:
        status = 2
        report = f"## Upstream release check\n\nCheck failed: {error}\n\nNo version conclusion was reached.\n"
    print(report)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        try:
            with Path(summary_path).open("a", encoding="utf-8") as summary:
                summary.write(report + "\n")
        except OSError as error:
            print(f"Cannot write GitHub Actions summary: {error}", file=sys.stderr)
            return 2
    return status


if __name__ == "__main__":
    sys.exit(main())
