"""Check the public Pages deployment independently of the weekly Git checkpoint."""

import argparse
import hashlib
import json
import re
import sys
from urllib.request import Request, urlopen


SITE = "https://bbuf.github.io/sglang-rings/"
UPSTREAM = "https://api.github.com/repos/sgl-project/sglang/commits/main"


def read(url):
    request = Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "sglang-rings-check"})
    with urlopen(request, timeout=30) as response:
        return response.read()


def inspect(fetch=read):
    # Pin the manifest before reading either file. A deployment can advance mid-check.
    directory = SITE + "assets/data/"
    manifest = json.loads(fetch(directory + "snapshot.json"))
    head = manifest["head"]
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("Expected a full published SHA")
    for name in ("rings.js", "lookup.js"):
        digest = manifest["sha256"][name]
        url = f"{directory}{name}?v={head}-{digest[:12]}"
        if hashlib.sha256(fetch(url)).hexdigest() != digest:
            raise ValueError(f"{name} differs from the published digest. Retry after deployment.")
    latest = json.loads(fetch(UPSTREAM))["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", latest):
        raise ValueError("Expected a full upstream SHA")
    return {
        "snapshot_date_utc": manifest["date"],
        "published": head,
        "upstream": latest,
        "same_revision": head == latest,
        "compare": f"https://github.com/sgl-project/sglang/compare/{head}...{latest}",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-current", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect()
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"Unable to verify the deployment: {exc}\n")
    print(json.dumps(result, indent=2))
    if args.require_current and not result["same_revision"]:
        sys.exit(1)
