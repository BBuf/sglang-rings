import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from city import apply_commits


class CityTests(unittest.TestCase):
    def test_rename_recreation_and_merge_across_a_month_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)

            def git(*args, at=None):
                env = dict(os.environ)
                if at:
                    env.update(GIT_AUTHOR_DATE=at, GIT_COMMITTER_DATE=at)
                return subprocess.check_output(["git", "-C", tmp, *args], env=env).decode().strip()

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Example")
            git("config", "user.email", "example@example.invalid")
            (repo / "original").write_text("one\ntwo\n")
            git("add", ".")
            git("commit", "-qm", "First file", at="2026-01-31T12:00:00Z")
            base = git("rev-parse", "HEAD")
            t0 = int(git("show", "-s", "--format=%ct", base))
            r = dict(meta=dict(t0=t0, head=base[:10], d0="2026-01-31", commits=1, files=1),
                     day=[0], alive=[1], lines=[2], ev=dict(c=[0], n=[2]),
                     b=dict(off=[0, 1], x=[0], z=[-0.62], a=[0], k=[0], m=[7],
                            birth=[0], death=[-1], bin=[0]), months=[dict(c1=None)],
                     modules=[{} for _ in range(8)], landmarks=[], events=[])
            paths = ["original"]
            initial = copy.deepcopy(r)

            git("mv", "original", "name => with\ttab")
            git("commit", "-qm", "Rename", at="2026-02-01T01:00:00Z")
            renamed = git("rev-parse", "HEAD")
            git("switch", "-qc", "feature")
            (repo / "from-branch").write_text("new\n")
            git("add", ".")
            git("commit", "-qm", "Feature", at="2026-02-01T02:00:00Z")
            git("switch", "-q", "main")
            git("rm", "-q", "name => with\ttab")
            git("commit", "-qm", "Remove", at="2026-02-01T03:00:00Z")
            (repo / "original").write_text("again\n")
            git("add", ".")
            git("commit", "-qm", "Reinvent", at="2026-02-01T04:00:00Z")
            git("merge", "--no-ff", "-qm", "Merge feature", "feature", at="2026-02-01T05:00:00Z")
            (repo / "from-branch").write_bytes(b"\0binary")
            git("commit", "-qam", "Switch to binary", at="2026-02-01T06:00:00Z")
            (repo / "from-branch").write_text("one\ntwo\n")
            git("commit", "-qam", "Switch back to text", at="2026-02-01T07:00:00Z")
            head = git("rev-parse", "HEAD")

            commits = apply_commits(r, paths, repo, base, head)
            self.assertEqual([c["subject"] for c in commits], ["Rename", "Remove", "Reinvent", "Merge feature",
                                                               "Switch to binary", "Switch back to text"])
            self.assertEqual([c["touched"] for c in commits], [[0], [0], [1], [2], [2], [2]])
            self.assertEqual([c["born"] for c in commits], [[], [], [1], [2], [], []])
            self.assertEqual(paths, ["name => with\ttab", "original", "from-branch"])
            self.assertEqual(r["alive"], [1, 1, 0, 1, 2, 2, 2])
            self.assertEqual(r["lines"], [2, 2, 0, 1, 2, 1, 3])
            self.assertEqual(r["months"][0]["c1"], 1)
            self.assertEqual(r["months"][1]["label"], "2026-02")
            self.assertEqual(apply_commits(r, paths, repo, head, head), [])
            replay_paths = ["original"]
            first = apply_commits(initial, replay_paths, repo, base, renamed)
            rest = apply_commits(initial, replay_paths, repo, renamed, head)
            self.assertEqual(first + rest, commits)
            self.assertEqual(initial, r)
