#!/usr/bin/env python3
"""Validate the published data pair and version its script URLs in the static page."""

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re


def read_bundle(path, name):
    data = path.read_bytes()
    prefix, separator, payload = data.partition(b"=")
    if not separator or prefix.strip() != f"window.{name}".encode():
        raise ValueError(f"{path} does not define window.{name}")
    return json.loads(payload.strip().removesuffix(b";")), hashlib.sha256(data).hexdigest()


def stamp(root: Path, sha: str, site_revision: str | None = None):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("The upstream revision must be a full Git commit SHA.")
    if site_revision is not None and not re.fullmatch(r"[0-9a-f]{40}", site_revision):
        raise ValueError("The site revision must be a full Git commit SHA.")
    directory = root / "assets/data"
    rings, rings_digest = read_bundle(directory / "rings.js", "RINGS")
    lookup, lookup_digest = read_bundle(directory / "lookup.js", "RINGS_X")
    meta = rings["meta"]
    commit_count = meta["commits"]
    end_date = date.fromisoformat(meta["d1"])
    if (
        not re.fullmatch(r"[0-9a-f]{8,40}", meta["head"])
        or not sha.startswith(meta["head"])
        or rings["months"][-1]["label"] != end_date.strftime("%Y-%m")
        or len(rings["day"]) != commit_count
        or len(lookup["h"]) != 8 * commit_count
        or lookup["h"][-8:] != sha[:8]
        or len(lookup["cp"]["off"]) != commit_count + 1
        or lookup["cp"]["off"][-1] != len(lookup["cp"]["p"])
        or len(lookup["paths"].split("\n")) != len(rings["b"]["x"])
    ):
        raise ValueError("The city and contributor files do not describe the same upstream revision.")
    hashes = {"rings.js": rings_digest, "lookup.js": lookup_digest}
    manifest = {"head": sha, "date": meta["d1"], "commits": commit_count, "sha256": hashes}
    if site_revision is not None:
        manifest["siteRevision"] = site_revision
    index_path = root / "index.html"
    html = index_path.read_text(encoding="utf-8")
    for name, digest in hashes.items():
        src = f"assets/data/{name}"
        pattern = rf'src="{re.escape(src)}(?:\?v=[^"]*)?"'
        html, count = re.subn(pattern, f'src="{src}?v={sha}-{digest[:12]}"', html)
        if count != 1:
            raise ValueError(f"Expected one script tag for {src} in index.html.")
    # The workflow validates a staging tree before publishing the whole directory together.
    index_path.write_text(html, encoding="utf-8")
    (directory / "snapshot.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sha", help="full upstream SGLang commit SHA")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--site-revision", help="site source commit for this Pages deployment")
    options = parser.parse_args()
    stamp(options.root, options.sha, options.site_revision)
