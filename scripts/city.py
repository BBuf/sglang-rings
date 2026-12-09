"""Advance the published SGLang city along an exact first-parent Git range."""

import bisect
import math
import re
import subprocess
from collections import defaultdict
from datetime import date, datetime, timezone


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def district(path):
    """Keep the district assigned at birth, using the original city's rules."""
    if path.startswith(("python/sglang/srt/layers/", "python/sglang/srt/models/")):
        return 1
    if path.startswith(("python/sglang/kernels/", "python/sglang/jit_kernel/", "sgl-kernel/", "3rdparty/")):
        return 2
    if path.startswith("python/sglang/multimodal_gen/"):
        return 3
    if path.startswith(("sgl-router/", "rust/", "sgl-model-gateway/", "sgl-pdlb/", "proto/", "experimental/")):
        return 4
    if path.startswith(("test/", "python/sglang/test/", ".github/", "scripts/")):
        return 5
    if path.startswith(("docs/", "docs_new/", "examples/", "benchmark/", "assets/", "playground/", "python/sglang/benchmark")):
        return 6
    return 0 if path.startswith("python/sglang/") else 7


def read_changes(repo, base, head):
    """Read raw statuses and numstat together, including merges and renames.

    Git's NUL-delimited path format preserves tabs and literal rename syntax.
    Each first-parent merge is compared to its first parent exactly once.
    """
    output = git(repo, "log", "--first-parent", "--reverse", "--diff-merges=first-parent",
                 "--no-ext-diff", "--no-textconv", "-M", "--raw", "--numstat", "--no-abbrev",
                 "-z", "--format=%x00@%H%x00%P%x00%ct%x00%s%x00", base + ".." + head)
    tokens = iter(output.split(b"\0"))
    info = None
    previous = base
    for token in tokens:
        if not token:
            continue
        token = token.removeprefix(b"\n")
        if re.fullmatch(rb"@[0-9a-f]{40}", token):
            if info is not None:
                yield info, raw, counts
            sha = token[1:].decode("ascii")
            parents = next(tokens).decode("ascii").split()
            if not parents or parents[0] != previous:
                raise ValueError(f"{previous} is not the first parent of {sha}")
            previous = sha
            info = (sha, int(next(tokens)), next(tokens).decode("utf-8", errors="replace"))
            raw, counts = [], {}
        elif token.startswith(b":"):
            status = token.split()[-1][:1].decode("ascii")
            if status not in ("A", "D", "R", "M", "T"):
                raise ValueError(f"Unexpected git status {status!r}")
            old = next(tokens).decode()
            new = next(tokens).decode() if status == "R" else old
            if "\n" in new:
                raise ValueError("The published lookup format cannot represent newlines in file names")
            raw.append((status, old, new))
        else:
            added, removed, path = token.split(b"\t", 2)
            if not path:
                next(tokens)  # old name of a rename
                path = next(tokens)
            counts[path.decode()] = (added, removed)
    if info is not None:
        yield info, raw, counts
    if previous != head:
        raise ValueError(f"The selected history never reached {head}")


def binary_change_sizes(repo, sha, paths):
    """A binary diff can also mean that only the *old* blob was binary.

    Diffing selected targets against Git's empty tree recovers the new text
    line count using Git's own binary handling, including file attributes.
    """
    if not paths:
        return {}
    empty = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
    records = git(repo, "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv",
                  "--numstat", "-z", empty, sha, "--", *paths)
    sizes = {}
    for entry in records.split(b"\0")[:-1]:
        added, _, path = entry.split(b"\t", 2)
        sizes[path.decode()] = None if added == b"-" else int(added)
    return sizes


def month_index(timestamp, origin):
    value = datetime.fromtimestamp(timestamp, timezone.utc)
    return (value.year - origin.year) * 12 + value.month - origin.month


def update_layout(rings, month_ends):
    """Recreate the original proportional month rings, preserving every building ID."""
    buildings = rings["b"]
    by_month = defaultdict(list)
    for idx, birth in enumerate(buildings["birth"]):
        if birth:
            by_month[buildings["k"][idx]].append(idx)

    origin = date.fromisoformat(rings["meta"]["d0"])
    end_month = month_index(rings["meta"]["lastTimestamp"], origin)
    seed_front = [0.0] * len(rings["day"])
    seed_front[0] = 1.12
    radius = 2.15
    months = []
    for k in range(end_month + 1):
        ids = by_month[k]
        start = radius
        rows = []
        remaining = len(ids)
        while remaining > 0 or not rows:
            capacity = max(1, int(2 * math.pi * radius)) if ids else 1
            rows.append((radius, capacity))
            remaining -= capacity
            radius += 1.0
        total = sum(cap for _, cap in rows)
        quotas = [len(ids) * cap / total for _, cap in rows]
        counts = [int(q) for q in quotas]
        for row in sorted(range(len(rows)), key=lambda j: quotas[j] - counts[j], reverse=True)[:len(ids) - sum(counts)]:
            counts[row] += 1
        slots = sorted(((s + 0.5) / count, row, rows[row][0])
                       for row, count in enumerate(counts) for s in range(count))
        pos = 0
        for group in range(len(rings["modules"])):
            # Increasing building IDs follow birth order, including ties within a commit.
            members = [idx for idx in ids if buildings["m"][idx] == group]
            section = sorted(slots[pos:pos + len(members)], key=lambda v: (v[1], v[0]))
            pos += len(members)
            for idx, (fraction, _, r) in zip(members, section):
                angle = 2 * math.pi * fraction
                buildings["x"][idx] = round(r * math.sin(angle), 2)
                buildings["z"][idx] = round(-r * math.cos(angle), 2)
                buildings["a"][idx] = round(-angle, 3)
                ci = buildings["birth"][idx]
                seed_front[ci] = max(seed_front[ci], r + 0.5)
        year, month0 = divmod(origin.year * 12 + origin.month - 1 + k, 12)
        gap = 2.4 if month0 == 11 else 0.55
        edge = radius - 0.5
        months.append(dict(label=f"{year:04}-{month0 + 1:02}", r0=round(start - 0.5, 2),
                           r1=round(edge, 2), n=len(ids),
                           line=round(edge + gap / 2, 2) if k < end_month else None,
                           c1=month_ends.get(k), year=month0 == 11))
        radius += gap
    rings["months"] = months
    rings["meta"]["radius"] = months[-1]["r1"]
    front = 0
    rings["front"] = []
    for value in seed_front:
        front = max(front, value)
        rings["front"].append(round(front, 2))


def apply_commits(rings, paths, git_dir, base_sha, head_sha):
    """Mutate the city and return per-commit building IDs for contributor attribution.

    `paths[i]` is the latest path for building i. IDs survive renames; a
    deletion followed by recreation receives a new ID. Raises before callers
    publish if the new live paths cannot be reconciled with the pinned Git tree.
    """
    base = git(git_dir, "rev-parse", "--verify", base_sha + "^{commit}").decode().strip()
    head = git(git_dir, "rev-parse", "--verify", head_sha + "^{commit}").decode().strip()
    meta = rings["meta"]
    if not base.startswith(meta["head"]):
        raise ValueError(f"Snapshot {meta['head']} does not match base {base}")
    if head == base:
        return []
    b = rings["b"]
    if len(paths) != len(b["birth"]) or len(rings["day"]) != meta["commits"]:
        raise ValueError("Published city and lookup index have different dimensions")
    live = {p: i for i, p in enumerate(paths) if b["death"][i] == -1}
    if len(live) != meta["files"]:
        raise ValueError("Duplicate live paths in the published city")
    ev = rings["ev"]
    history = [list(zip(ev["c"][lo:hi], ev["n"][lo:hi])) for lo, hi in zip(b["off"], b["off"][1:])]
    origin = date.fromisoformat(meta["d0"])
    last = meta.get("lastTimestamp") or int(git(git_dir, "show", "-s", "--format=%ct", base))
    month = month_index(last, origin)
    month_ends = {k: row["c1"] for k, row in enumerate(rings["months"]) if row["c1"] is not None}
    lines = rings["lines"][-1]
    commits = []
    for (sha, timestamp, subject), raw, counts in read_changes(git_dir, base, head):
        ci = len(rings["day"])
        last = max(last, timestamp)
        next_month = month_index(last, origin)
        for k in range(month, next_month):
            month_ends[k] = ci
        month = next_month
        # Resolve old IDs before mutating paths: Git describes a whole tree
        # transition, so renames can cross or free a name that is reintroduced.
        changes = [(kind, new, None if kind == "A" else live[old]) for kind, old, new in raw]
        for kind, old, _ in raw:
            if kind in ("D", "R"):
                del live[old]
        binary_targets = [new for kind, new, _ in changes if kind in ("R", "M", "T") and counts[new][0] == b"-"]
        binary_sizes = binary_change_sizes(git_dir, sha, binary_targets)
        born, touched = [], []
        for kind, new, idx in changes:
            added, removed = counts[new]
            binary = added == b"-"
            if idx is None:
                idx = len(paths)
                born.append(idx)
                paths.append(new)
                b["birth"].append(ci)
                b["death"].append(-1)
                b["bin"].append(int(binary))
                b["m"].append(district(new))
                b["k"].append(month)
                for key in ("x", "z", "a"):
                    b[key].append(0)
                history.append([])
            prev = history[idx][-1][1] if history[idx] else 0
            if kind == "D":
                b["death"][idx] = ci
                size = 0
            else:
                if new in live and live[new] != idx:
                    raise ValueError(f"{sha}: duplicate live path {new}")
                live[new] = idx
                paths[idx] = new
                if binary:
                    new_lines = binary_sizes[new] if kind != "A" else None
                    size = 0 if new_lines is None else new_lines
                    if new_lines is not None:
                        b["bin"][idx] = 0
                else:
                    b["bin"][idx] = 0
                    size = max(0, prev + int(added) - int(removed))
            history[idx].append((ci, size))
            lines += size - prev
            touched.append(idx)
        rings["day"].append(round((last - meta["t0"]) / 86400, 3))
        rings["alive"].append(len(live))
        rings["lines"].append(lines)
        commits.append(dict(sha=sha, index=ci, subject=subject, born=born, touched=touched))

    # ls-tree includes submodule gitlinks, matching the diff's tracked paths.
    tree = git(git_dir, "ls-tree", "-rz", "--name-only", head).decode().split("\0")[:-1]
    if set(tree) != set(live):
        raise ValueError(f"Live building paths differ from {head}'s tree by {len(set(tree) ^ set(live))} paths")
    offsets, ev_c, ev_n = [0], [], []
    for events in history:
        for ci, n in events:
            ev_c.append(ci)
            ev_n.append(n)
        offsets.append(len(ev_c))
    b["off"], rings["ev"] = offsets, {"c": ev_c, "n": ev_n}
    meta.update(head=head, d1=datetime.fromtimestamp(last, timezone.utc).date().isoformat(), lastTimestamp=last,
                days=rings["day"][-1], commits=len(rings["day"]), buildings=len(paths), files=len(live), lines=lines)
    update_layout(rings, month_ends)
    for i, mod in enumerate(rings["modules"]):
        mod["n"] = b["m"].count(i)
        mod["alive"] = sum(b["m"][idx] == i for idx in live.values())
    rings["landmarks"] = [dict(i=live[entry["path"]], name=entry["name"], path=entry["path"],
                               lines=history[live[entry["path"]]][-1][1])
                          for entry in rings["landmarks"] if entry["path"] in live]
    for event in rings["events"]:
        if event.get("c") is None:
            noon = datetime.fromisoformat(event["date"]).replace(hour=12, tzinfo=timezone.utc)
            if noon.timestamp() <= last:
                event["c"] = max(0, bisect.bisect_right(rings["day"], (noon.timestamp() - meta["t0"]) / 86400) - 1)
    return commits
