"""Append GitHub authors and co-authors to the two public city indexes."""

import json
import re
import subprocess
import time


# The same exclusions as the original city. GraphQL only exposes linked logins here.
EXCLUDED = {
    "actions-user", "ai-bot-easy", "claude", "codex", "copilot", "cursoragent",
    "devin", "kernel-design-agents", "metamergebot", "openhands-agent",
    "sglang-bot", "sglang-npu-bot", "sisyphus-dev-ai", "web-flow",
}
OWNER = "sgl-project"
REPO = "sglang"
BATCH_SIZE = 40
AUTHOR_FIELDS = "nodes { user { login } } pageInfo { hasNextPage endCursor }"


def github_graphql(query):
    payload = json.dumps({"query": query})
    for attempt in range(3):
        result = subprocess.run(
            ["gh", "api", "graphql", "--input", "-"],
            input=payload, text=True, capture_output=True, timeout=120,
        )
        if result.returncode == 0:
            response = json.loads(result.stdout)
            if response.get("errors"):
                raise RuntimeError(str(response["errors"]))
            return response["data"]["repository"]
        if attempt < 2:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"GitHub author lookup failed: {result.stderr.strip()}")


def query_authors(shas, graphql=github_graphql):
    """Fetch only the required commit objects, preserving GitHub's author order."""
    if any(re.fullmatch(r"[0-9a-f]{40}", sha) is None for sha in shas):
        raise ValueError("Expected complete Git commit IDs")

    def query(fields):
        return graphql(f'{{repository(owner:"{OWNER}",name:"{REPO}"){{{fields}}}}}')

    def field(alias, sha, after=None):
        cursor = "" if after is None else ",after:" + json.dumps(after)
        return (f'{alias}:object(oid:"{sha}"){{... on Commit{{oid '
                f'authors(first:100{cursor}){{{AUTHOR_FIELDS}}}}}}}')

    result = {}
    for start in range(0, len(shas), BATCH_SIZE):
        batch = shas[start:start + BATCH_SIZE]
        objects = query(" ".join(field(f"c{i}", sha) for i, sha in enumerate(batch)))
        for i, sha in enumerate(batch):
            obj = objects[f"c{i}"]
            logins = []
            previous_cursor = None
            while True:
                if not obj or obj["oid"] != sha:
                    raise ValueError(f"GitHub did not resolve commit {sha}")
                authors = obj["authors"]
                logins.extend(n["user"]["login"] for n in authors["nodes"] if n["user"])
                page = authors["pageInfo"]
                if not page["hasNextPage"]:
                    break
                cursor = page["endCursor"]
                if not cursor or cursor == previous_cursor:
                    raise ValueError(f"Missing next page of authors for {sha}")
                previous_cursor = cursor
                obj = query(field("commit", sha, cursor))["commit"]
            result[sha] = logins
    return result


def update_contributors(rings, lookup, paths, commits, fetch=query_authors):
    """Append commits in first-parent order, retaining all previous person IDs."""
    people = rings["people"]
    counts = rings["ppl"]
    offsets, person_ids = lookup["cp"]["off"], lookup["cp"]["p"]
    start = len(counts)
    if (len(offsets) != start + 1 or offsets[-1] != len(person_ids)
            or len(lookup["h"]) != 8 * start or len(lookup["subj"]) != len(people)):
        raise ValueError("The starting commit and contributor indexes disagree")
    if len(paths) != len(rings["b"]["birth"]) or any("\n" in path for path in paths):
        raise ValueError("The path index cannot represent the updated buildings")

    shas = [commit["sha"] for commit in commits]
    if any(c["index"] != start + i for i, c in enumerate(commits)):
        raise ValueError("New commits must continue the existing first-parent index")
    authors = fetch(shas) if shas else {}
    if set(authors) != set(shas):
        raise ValueError("Incomplete GitHub author lookup")

    by_login = {login.lower(): i for i, (login, _) in enumerate(people)}
    for commit in commits:
        seen = set()
        for login in authors[commit["sha"]]:
            key = login.lower()
            if key in seen or key in EXCLUDED or key.endswith(("[bot]", "-bot")):
                continue
            seen.add(key)
            if key not in by_login:
                by_login[key] = len(people)
                people.append([login, commit["index"]])
                lookup["subj"].append(commit["subject"][:120])
            person_ids.append(by_login[key])
        offsets.append(len(person_ids))
        counts.append(len(people))

    lookup["h"] += "".join(sha[:8] for sha in shas)
    lookup["paths"] = "\n".join(paths)
    rings["meta"]["people"] = len(people)
