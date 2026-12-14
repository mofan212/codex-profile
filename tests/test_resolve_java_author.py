"""在隔离的 Git 历史中检查 Java 类署名。"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = (Path(__file__).resolve().parents[1] / "profile" / "skills" /
          "java-backend-coding" / "scripts" / "resolve_java_author.py")


class JavaAuthorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        HOME=str(self.repo), XDG_CONFIG_HOME=str(self.repo))
        self.git("init", "-q")
        self.git("config", "user.name", "mofan")
        self.git("config", "user.email", "mofan@example.com")
        self.index = 0

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def add_classes(self, *authors):
        for author in authors:
            self.index += 1
            name = f"Example{self.index}"
            (self.repo / f"{name}.java").write_text(
                f"/**\n * @author {author}\n */\nclass {name} {{}}\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "Add Java classes")

    def resolve(self):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--plain"],
            env=self.env, capture_output=True, text=True, encoding="utf-8")

    def assert_author(self, expected):
        result = self.resolve()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), expected)

    def test_single_copied_class_does_not_override_git_name(self):
        self.add_classes("zhangsan")
        self.assert_author("mofan")

    def test_bulk_copy_counts_as_one_commit(self):
        self.add_classes(*(["zhangsan"] * 10))
        self.assert_author("mofan")

    def test_two_votes_are_not_enough_for_a_tie(self):
        for author in ("cheny", "cheny", "zhangsan", "zhangsan"):
            self.add_classes(author)
        self.assert_author("mofan")

    def test_stable_alias_outvotes_bulk_copy(self):
        self.add_classes("cheny")
        self.add_classes("cheny")
        self.add_classes(*(["zhangsan"] * 10))
        self.assert_author("cheny")

    def test_mixed_and_unsigned_commits_are_not_votes(self):
        self.add_classes("cheny")
        self.add_classes("cheny")
        self.add_classes("zhangsan", "lisi")
        self.add_classes("")
        self.assert_author("cheny")

    def test_no_history_uses_git_name(self):
        self.assert_author("mofan")

    def test_no_git_name_and_insufficient_history_fails(self):
        self.add_classes("zhangsan")
        self.git("config", "--unset", "user.name")
        result = self.resolve()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("user.name", result.stderr)
