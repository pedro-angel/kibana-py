#!/usr/bin/env python3
"""Tests of scripts/independent-review.sh that the shared test file does not have yet: what
`withdraw` and `revoke` do when GitHub fails between their steps. Run by the pre-commit hook
test-independent-review-local. Delete this file when the shared tests cover these cases.
"""

import unittest

import test_independent_review as shared

# GitHub answers the first read of the comments (two pages), and refuses the next one.
SECOND_READ_FAILS = """if method == "GET" and path.endswith("/comments"):
    seen = [json.loads(line)[:2] for line in open(stub / "calls.jsonl")]
    if seen.count(["GET", path]) > 2:
        sys.exit("gh: Server Error (HTTP 502)")
if "/compare/" in path:
"""


class GitHubFails(shared.Review):
    def second_read_fails(self):
        text = shared.GH.replace('if "/compare/" in path:\n', SECOND_READ_FAILS, 1)
        self.assertIn("seen.count", text)
        (self.stub / "gh").write_text(text)

    def test_withdraw_says_that_it_cannot_read_the_comments(self):
        self.change()
        self.issue()
        self.second_read_fails()
        out = self.script("withdraw", self.head, want=1)
        self.assertIn("cannot read the comments of #8", out)
        self.assertEqual(self.writes(), [])

    def test_revoke_says_that_it_cannot_read_the_comments(self):
        self.blocked()
        self.clear(self.head)
        self.second_read_fails()
        out = self.review("revoke", self.dir, want=1)
        self.assertIn("cannot read the comments of #7", out)
        self.assertEqual(self.writes(), [])

    def test_revoke_names_a_comment_that_github_did_not_delete(self):
        self.blocked()
        self.clear(self.head)
        del self.routes["DELETE repos/pedro-angel/r/issues/comments/9"]
        out = self.review("revoke", self.dir, want=1)
        self.assertIn("did not delete the CLEAR comment 9 on #7", out)
        # The gate is not re-run, because the comment would let it pass again.
        self.assertEqual([method for method, _ in self.writes()], ["DELETE"])

    def test_revoke_names_an_issue_that_github_did_not_close(self):
        self.prepare_new()
        self.blocked()
        self.issue()
        del self.routes["PATCH repos/pedro-angel/r/issues/8"]
        out = self.review("revoke", self.dir, want=1)
        self.assertIn("GitHub did not close issue 8", out)
        self.assertNotIn("Closed issue", out)
        self.assertEqual([method for method, _ in self.writes()], ["DELETE", "PATCH"])


if __name__ == "__main__":
    unittest.main()
