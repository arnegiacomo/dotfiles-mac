import subprocess
import tempfile
import unittest
from pathlib import Path

import review

GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


class StripLineTest(unittest.TestCase):
    def strip(self, line, styles=(review.SLASH, review.C_BLOCK), kind="all"):
        return review.strip_line(line, styles, review.KINDS[kind])

    def test_whole_line_marker_deletes_the_line(self):
        for line in ("//R: rename", "    // review: rename", "// Q: why?", "//question: why?", "// n: x", "// NITPICK: x"):
            self.assertIsNone(self.strip(line), line)

    def test_trailing_marker_keeps_the_code(self):
        self.assertEqual(self.strip("    foo();  // R: rename"), "    foo();")

    def test_other_comments_are_kept(self):
        for line in ("// regular comment", "// TODO: later", "// R without colon", 'call("http://r:8080");', "foo(); //x R: y"):
            self.assertEqual(self.strip(line), line)

    def test_kind_limits_which_tags_are_stripped(self):
        self.assertEqual(self.strip("// I: why this exists", kind="human"), "// I: why this exists")
        self.assertIsNone(self.strip("// Intent: why this exists", kind="all"))

    def test_comment_syntaxes(self):
        self.assertIsNone(self.strip("# R: x", (review.HASH,)))
        self.assertIsNone(self.strip("-- q: x", (review.DASH, review.C_BLOCK)))
        self.assertIsNone(self.strip("  <!-- N: x -->", (review.HTML,)))
        self.assertEqual(self.strip("<p>hi</p> <!-- R: x -->", (review.HTML,)), "<p>hi</p>")
        self.assertEqual(self.strip("a { color: red; } /* R: x */", (review.C_BLOCK,)), "a { color: red; }")
        self.assertEqual(self.strip("# Review: heading", (review.HTML,)), "# Review: heading")

    def test_crlf_is_kept(self):
        self.assertEqual(self.strip("foo(); // R: x\r"), "foo();\r")


class RepoTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        self.git("init", "-q")
        self.write("Committed.java", "class A {\n    // R: committed long ago\n}\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")

    def git(self, *args):
        subprocess.run([*GIT, *args], cwd=self.repo, check=True, capture_output=True)

    def write(self, name, text):
        (self.repo / name).write_text(text)

    def read(self, name):
        return (self.repo / name).read_text()

    def test_committed_lines_are_untouched(self):
        self.write("Committed.java", "class A {\n    // R: committed long ago\n    int x; // Q: why?\n}\n")
        self.assertEqual([(m.line, m.tag, m.text) for m in review.scan(self.repo)], [(3, "Q", "why?")])
        self.assertEqual(review.strip(self.repo, review.KINDS["all"]), 1)
        self.assertEqual(self.read("Committed.java"), "class A {\n    // R: committed long ago\n    int x;\n}\n")

    def test_untracked_and_staged_files_are_stripped(self):
        self.write("new.py", "# I: why\nx = 1  # n: name\n+++ b/fake.py\n")
        self.write("staged.sql", "-- R: x\nselect 1;\n")
        self.git("add", "staged.sql")
        review.strip(self.repo, review.KINDS["all"])
        self.assertEqual(self.read("new.py"), "x = 1\n+++ b/fake.py\n")
        self.assertEqual(self.read("staged.sql"), "select 1;\n")
        self.assertEqual(review.scan(self.repo), [])

    def test_human_strip_keeps_intent_notes(self):
        self.write("a.ts", "// I: why\n// R: no\nconst a = 1;\n")
        review.strip(self.repo, review.KINDS["human"])
        self.assertEqual(self.read("a.ts"), "// I: why\nconst a = 1;\n")

    def test_unknown_file_type_is_listed_but_left_alone(self):
        self.write("data.json", '{\n  "a": 1 // R: wrong\n}\n')
        self.assertEqual(review.strip(self.repo, review.KINDS["all"]), 0)
        self.assertEqual([(m.tag, m.strippable) for m in review.scan(self.repo)], [("R", False)])

    def test_script_with_shebang_uses_hash_comments(self):
        self.write("run", "#!/bin/sh\n# R: x\necho hi\n")
        review.strip(self.repo, review.KINDS["all"])
        self.assertEqual(self.read("run"), "#!/bin/sh\necho hi\n")

    def test_changes_since_snapshot(self):
        self.write("a.ts", "const a = 1;\n")
        tree = review.working_tree(self.repo)
        self.write("a.ts", "const a = 2;\n")
        self.assertNotEqual(tree, review.working_tree(self.repo))
        self.assertEqual(review.added_lines(self.repo), {"a.ts": {1}})


if __name__ == "__main__":
    unittest.main()
