#!/usr/bin/env python3
"""Build the static city from a published checkpoint and upstream first-parent changes."""
import argparse
import bisect
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from city import apply_commits
from contributors import update_contributors
from stamp_snapshot import read_bundle, stamp

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "https://github.com/sgl-project/sglang.git"
API = "repos/sgl-project/sglang"
BUNDLES = {"rings.js": "RINGS", "lookup.js": "RINGS_X"}


def public_api(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", endpoint], text=True))


def update_project_stats(rings):
    meta = rings["meta"]
    observed = datetime.now(timezone.utc)
    stars = public_api(API)["stargazers_count"]
    day = round((observed.timestamp() - meta["t0"]) / 86400, 2)
    # Keep one observation per UTC date going forward. Historical samples stay intact.
    if meta.get("starsObservedOn") == observed.date().isoformat():
        rings["stars"][-1] = [day, stars]
    else:
        rings["stars"].append([day, stars])
    meta.update(stars=stars, starsObservedOn=observed.date().isoformat())

    known = {tag for tag, _ in rings["rel"]}
    series = {tag.rsplit(".", 1)[0] for tag in known}
    first = date.fromisoformat(meta.get("releaseCoverageThrough", "2026-11-11"))
    cutoff = datetime.fromtimestamp(meta["lastTimestamp"], timezone.utc)
    fresh = []
    for page in range(1, 1000):
        releases = public_api(f"{API}/releases?per_page=100&page={page}")
        for release in releases:
            tag = release["tag_name"]
            if (release["draft"] or release["prerelease"] or tag in known
                    or not re.fullmatch(r"v\d+\.\d+\.\d+", tag)):
                continue
            published = datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
            if first <= published.date() and published <= cutoff:
                fresh.append((published, tag))
        if len(releases) < 100 or all(r["published_at"] and r["published_at"][:10] < first.isoformat() for r in releases):
            break
    for published, tag in sorted(fresh):
        release_day = (published.timestamp() - meta["t0"]) / 86400
        rings["rel"].append([tag, round(release_day, 2)])
        minor = tag.rsplit(".", 1)[0]
        if minor not in series:
            ci = max(0, bisect.bisect_right(rings["day"], release_day) - 1)
            rings["marks"].append(dict(c=ci, zh=minor + " 发布", en=minor + " released", kind="release"))
            series.add(minor)
    rings["rel"].sort(key=lambda entry: entry[1])
    rings["marks"].sort(key=lambda entry: entry["c"])
    meta["releaseCoverageThrough"] = cutoff.date().isoformat()


def read_checkpoint(directory):
    data = {symbol: read_bundle(directory / name, symbol) for name, symbol in BUNDLES.items()}
    manifest_path = directory / "snapshot.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if (manifest["sha256"] != {name: data[symbol][1] for name, symbol in BUNDLES.items()}
                or not manifest["head"].startswith(data["RINGS"][0]["meta"]["head"])):
            raise ValueError("Checkpoint digests or upstream revision do not match")
    return data["RINGS"][0], data["RINGS_X"][0]


def fetch_history(destination, base_date, head):
    # The two-day overlap includes the checkpoint tree even near a UTC date boundary.
    since = date.fromisoformat(base_date) - timedelta(days=2)
    subprocess.run(["git", "init", "--bare", "--quiet", str(destination)], check=True)
    subprocess.run(["git", "-C", str(destination), "fetch", "--quiet", "--no-tags",
                    "--shallow-since=" + since.isoformat() + "T00:00:00Z", UPSTREAM, head], check=True)


def write_checkpoint(site, destination, head):
    dest = destination / "assets/data"
    for name in BUNDLES:
        shutil.copyfile(site / "assets/data" / name, dest / name)
    stamp(destination, head)


def build(args):
    seed_dir = ROOT / "assets/data"
    seed, lookup = read_checkpoint(seed_dir)
    checkpoint_date = date.fromisoformat(seed["meta"]["d1"])
    rings = seed
    if args.cache and (args.cache / "snapshot.json").is_file():
        try:
            newer, newer_lookup = read_checkpoint(args.cache)
            if (newer["meta"]["commits"] >= seed["meta"]["commits"]
                    and newer_lookup["h"].startswith(lookup["h"])):
                rings, lookup = newer, newer_lookup
        except (KeyError, ValueError, OSError) as error:
            print(f"Ignoring incomplete cache: {error}")
    head = args.head or public_api(API + "/commits/main")["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("Expected a full upstream revision")
    base = rings["meta"]["head"]
    if not head.startswith(base):
        with tempfile.TemporaryDirectory(prefix="rings-git-") as tmp:
            repo = args.git_dir
            if repo is None:
                repo = Path(tmp) / "upstream.git"
                fetch_history(repo, rings["meta"]["d1"], head)
            paths = lookup["paths"].split("\n")
            commits = apply_commits(rings, paths, repo, base, head)
            update_contributors(rings, lookup, paths, commits)
            print(f"Added {len(commits)} first-parent commits", flush=True)
    # Include the source/observation times on release and star data even for a local bootstrap.
    if "lastTimestamp" in rings["meta"] and (
            rings["meta"].get("releaseCoverageThrough") != rings["meta"]["d1"]
            or rings["meta"].get("statsHead") != head):
        update_project_stats(rings)
        rings["meta"]["statsHead"] = head
    dest = args.output
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "index.html", dest / "index.html")
    shutil.copyfile(ROOT / ".nojekyll", dest / ".nojekyll")
    shutil.copytree(ROOT / "assets", dest / "assets", dirs_exist_ok=True)
    data = dest / "assets/data"
    for filename, symbol in BUNDLES.items():
        payload = rings if symbol == "RINGS" else lookup
        js = f"window.{symbol} = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
        (data / filename).write_text(js, encoding="utf-8")
    manifest = stamp(dest, head, args.site_revision)
    if args.cache:
        args.cache.mkdir(exist_ok=True, parents=True)
        for name in [*BUNDLES, "snapshot.json"]:
            shutil.copyfile(data / name, args.cache / name)
    age = date.fromisoformat(manifest["date"]) - checkpoint_date
    if args.checkpoint or (args.checkpoint_if_due and age.days >= 7):
        write_checkpoint(dest, ROOT, head)
    print(f"{manifest['date']} UTC • {head} • {manifest['commits']} commits • {rings['meta']['people']} contributors")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="staging directory for the Pages artifact")
    parser.add_argument("--git-dir", type=Path, help="existing upstream SGLang Git repository")
    parser.add_argument("--head", help="pinned SGLang main commit (default: current upstream tip)")
    parser.add_argument("--cache", type=Path, help="validated incremental city-data cache")
    parser.add_argument("--site-revision", help="profile site source revision to record in its manifest")
    parser.add_argument("--checkpoint", action="store_true", help="update the tracked bootstrap snapshot")
    parser.add_argument("--checkpoint-if-due", action="store_true", help="update the tracked checkpoint after seven days")
    options = parser.parse_args()
    if options.output.resolve() == ROOT or (ROOT / "assets").resolve() in options.output.resolve().parents:
        parser.error("use a separate staging directory")
    build(options)
