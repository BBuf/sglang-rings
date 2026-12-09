import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from contributors import query_authors, update_contributors


class ContributorTests(unittest.TestCase):
    def test_paged_authors_and_unlinked_user(self):
        sha = "a" * 40
        queries = []

        def github(query):
            queries.append(query)
            more = len(queries) == 1
            key = "c0" if more else "commit"
            return {key: {
                "oid": sha,
                "authors": {
                    "nodes": [{"user": None}, {"user": {"login": "A" if more else "B"}}],
                    "pageInfo": {"hasNextPage": more, "endCursor": "next" if more else "last"},
                },
            }}

        self.assertEqual(query_authors([sha], github), {sha: ["A", "B"]})
        self.assertIn('after:"next"', queries[1])
        self.assertEqual(len(queries), 2)

    def test_append_preserves_ids_and_credits_coauthors_once(self):
        first, second = "b" * 40, "c" * 40
        rings = {"people": [["Ana", 0]], "ppl": [1], "meta": {"people": 1},
                 "b": {"birth": [0, 2]}}
        lookup = {"h": "0" * 8, "cp": {"p": [0], "off": [0, 1]}, "subj": ["Add a file"]}
        commits = [{"index": 1, "sha": first, "subject": "Rename a file"},
                   {"index": 2, "sha": second, "subject": "Add another file"}]
        paths = ["renamed-file", "second-file"]
        authors = {first: ["Claude", "dependabot[bot]", "ana", "CoAuthor", "coauthor"],
                   second: ["automation-bot"]}

        update_contributors(rings, lookup, paths, commits, lambda _: authors)
        self.assertEqual(rings["people"], [["Ana", 0], ["CoAuthor", 1]])
        self.assertEqual(rings["ppl"], [1, 2, 2])
        self.assertEqual(rings["meta"]["people"], 2)
        self.assertEqual(lookup["cp"], {"p": [0, 0, 1], "off": [0, 1, 3, 3]})
        self.assertEqual(lookup["subj"], ["Add a file", "Rename a file"])
        self.assertEqual(lookup["h"], "0" * 8 + first[:8] + second[:8])
        self.assertEqual(lookup["paths"].split("\n"), paths)
        update_contributors(rings, lookup, paths, [], lambda _: self.fail("unexpected API call"))
        self.assertEqual(rings["ppl"], [1, 2, 2])

    def test_unresolved_commit_is_not_published_as_no_authors(self):
        with self.assertRaisesRegex(ValueError, "did not resolve"):
            query_authors(["b" * 40], lambda _: {"c0": None})


if __name__ == "__main__":
    unittest.main()
