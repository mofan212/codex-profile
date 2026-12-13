import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import product
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import install_codex_profile as installer


INSTALL_PATH = REPO_ROOT / "install.py"
CLEANUP_PATH = REPO_ROOT / "scripts" / "cleanup_legacy_codex_skills.py"


def link_directory(link, directory):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(directory), str(link))
    else:
        link.symlink_to(directory, target_is_directory=True)


class CodexInstallConfirmationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.home = self.root / "user"
        self.home.mkdir()
        self.codex_home = self.root / "custom-codex"
        self.agents_home = self.root / "custom-agents"
        self.gemini_home = self.home / ".gemini"
        self.dsh_home = self.home / ".dsh"
        self.workbuddy_home = self.home / ".workbuddy"
        environment = patch.dict(os.environ, {
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        environment.start()
        self.addCleanup(environment.stop)

    def run_install(self, *args, input_text=None):
        return subprocess.run(
            [sys.executable, str(INSTALL_PATH),
             "--codex-home", str(self.codex_home),
             "--agents-home", str(self.agents_home), *args],
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def snapshot(self):
        return {
            path.relative_to(self.root): path.read_bytes() if path.is_file() else None
            for path in self.root.rglob("*")
        }

    def prepare_optional_targets(self):
        self.codex_home.mkdir()
        (self.codex_home / "AGENTS.md").write_text("原有 Codex 规则", encoding="utf-8")
        self.gemini_home.mkdir()
        (self.gemini_home / "GEMINI.md").write_text("原有 Gemini 规则", encoding="utf-8")
        self.dsh_home.mkdir()
        (self.dsh_home / "AGENTS.md").write_text("原有规则", encoding="utf-8")
        stale_skill = self.workbuddy_home / "skills" / "removed-skill"
        stale_skill.mkdir(parents=True)
        (stale_skill / "SKILL.md").write_text("旧 Skill", encoding="utf-8")
        (self.workbuddy_home / ".agents-profile-install.json").write_text(
            json.dumps({"skills": ["removed-skill"]}), encoding="utf-8"
        )

    def test_dry_run_names_global_rules_source_and_install_target(self):
        with tempfile.TemporaryDirectory() as codex_home, tempfile.TemporaryDirectory() as agents_home:
            codex_home = str(Path(codex_home).resolve())
            agents_home = str(Path(agents_home).resolve())
            result = subprocess.run(
                [
                    sys.executable,
                    str(INSTALL_PATH),
                    "--codex-home",
                    codex_home,
                    "--agents-home",
                    agents_home,
                    "--dry-run",
                ],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

        self.assertIn("global-rules.md", result.stdout)
        self.assertIn(str(Path(codex_home) / "AGENTS.md"), result.stdout)
        self.assertNotIn("AGENTS.md 会写入", result.stdout)

    def test_help_names_global_rules_source_and_install_target(self):
        result = subprocess.run(
            [sys.executable, str(INSTALL_PATH), "--help"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        self.assertIn("profile/global-rules.md", result.stdout)
        self.assertIn("profile/dsh-global-rules.md", result.stdout)
        self.assertIn("~/.codex/AGENTS.md", result.stdout)
        self.assertIn("~/.gemini/GEMINI.md", result.stdout)
        self.assertIn("must already exist", result.stdout)
        self.assertIn("~/.dsh/AGENTS.md", result.stdout)
        self.assertIn("~/.workbuddy/skills", result.stdout)

    def test_real_install_requires_confirmation_before_writing(self):
        with tempfile.TemporaryDirectory() as codex_home, tempfile.TemporaryDirectory() as agents_home:
            codex_home = str(Path(codex_home).resolve())
            agents_home = str(Path(agents_home).resolve())
            result = subprocess.run(
                [
                    sys.executable,
                    str(INSTALL_PATH),
                    "--codex-home",
                    codex_home,
                    "--agents-home",
                    agents_home,
                ],
                input="no\n",
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((Path(codex_home) / "AGENTS.md").exists())
            self.assertFalse((Path(agents_home) / "skills").exists())

    def test_yes_flag_allows_non_interactive_install(self):
        with tempfile.TemporaryDirectory() as codex_home, tempfile.TemporaryDirectory() as agents_home:
            codex_home = str(Path(codex_home).resolve())
            agents_home = str(Path(agents_home).resolve())
            result = subprocess.run(
                [
                    sys.executable,
                    str(INSTALL_PATH),
                    "--codex-home",
                    codex_home,
                    "--agents-home",
                    agents_home,
                    "--yes",
                ],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

            self.assertTrue((Path(codex_home) / "AGENTS.md").is_file())
            self.assertTrue((Path(agents_home) / "skills").is_dir())
            self.assertIn(
                f"profile/global-rules.md -> {Path(codex_home) / 'AGENTS.md'}",
                result.stdout,
            )
            self.assertFalse(self.dsh_home.exists())
            self.assertFalse(self.workbuddy_home.exists())

    def test_installs_dsh_rules_from_dsh_source_when_only_dsh_directory_exists(self):
        self.dsh_home.mkdir()
        (self.dsh_home / "AGENTS.md").write_text("原有规则", encoding="utf-8")

        result = self.run_install("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        profile = REPO_ROOT / "profile"
        self.assertEqual(
            (self.dsh_home / "AGENTS.md").read_bytes(),
            (profile / "dsh-global-rules.md").read_bytes(),
        )
        self.assertFalse(self.codex_home.exists())
        self.assertFalse(self.gemini_home.exists())
        self.assertFalse(self.workbuddy_home.exists())

    def test_default_rule_directories_are_detected_independently(self):
        profile = REPO_ROOT / "profile"
        for flags in product((False, True), repeat=3):
            with self.subTest(existing=flags):
                case_home = self.home / "".join(str(int(flag)) for flag in flags)
                case_home.mkdir()
                targets = (
                    (case_home / ".codex", "AGENTS.md", "global-rules.md"),
                    (case_home / ".gemini", "GEMINI.md", "global-rules.md"),
                    (case_home / ".dsh", "AGENTS.md", "dsh-global-rules.md"),
                )
                for (directory, filename, _), exists in zip(targets, flags):
                    if exists:
                        directory.mkdir()
                        (directory / filename).write_text("原有规则", encoding="utf-8")
                        (directory / "unrelated.txt").write_text("保留", encoding="utf-8")
                with patch.dict(os.environ, {"HOME": str(case_home), "USERPROFILE": str(case_home)}):
                    result = subprocess.run(
                        [sys.executable, str(INSTALL_PATH), "--yes"],
                        capture_output=True, text=True, encoding="utf-8",
                    )
                self.assertEqual(result.returncode, 0, result.stderr)
                for (directory, filename, source), exists in zip(targets, flags):
                    if exists:
                        self.assertEqual((directory / filename).read_bytes(), (profile / source).read_bytes())
                        self.assertEqual((directory / "unrelated.txt").read_text(encoding="utf-8"), "保留")
                    else:
                        self.assertFalse(directory.exists())
                        self.assertIn(f"skip optional directory {directory}", result.stdout)
                self.assertTrue((case_home / ".agents" / "skills").is_dir())
                self.assertFalse((case_home / ".gemini" / "config" / "skills").exists())

    def test_custom_codex_home_must_exist_and_does_not_redirect_gemini(self):
        default_codex = self.home / ".codex"
        default_codex.mkdir()
        (default_codex / "AGENTS.md").write_text("保留默认规则", encoding="utf-8")
        self.gemini_home.mkdir()
        (self.gemini_home / "AGENTS.md").write_text("保留其他入口", encoding="utf-8")

        result = self.run_install("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.codex_home.exists())
        self.assertEqual((default_codex / "AGENTS.md").read_text(encoding="utf-8"), "保留默认规则")
        self.assertEqual((self.gemini_home / "AGENTS.md").read_text(encoding="utf-8"), "保留其他入口")
        source = (REPO_ROOT / "profile" / "global-rules.md").read_bytes()
        self.assertEqual((self.gemini_home / "GEMINI.md").read_bytes(), source)

        self.codex_home.mkdir()
        result = self.run_install("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.codex_home / "AGENTS.md").read_bytes(), source)
        self.assertEqual((self.gemini_home / "GEMINI.md").read_bytes(), source)
        self.assertEqual((default_codex / "AGENTS.md").read_text(encoding="utf-8"), "保留默认规则")

    def test_dry_run_skips_missing_rule_directories_without_writing(self):
        before = self.snapshot()

        result = self.run_install("--dry-run")

        self.assertEqual(result.returncode, 0, result.stderr)
        for directory in (self.codex_home, self.gemini_home, self.dsh_home):
            self.assertIn(f"skip optional directory {directory}", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_creates_skills_when_only_workbuddy_directory_exists(self):
        self.workbuddy_home.mkdir()

        result = self.run_install("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        source = REPO_ROOT / "profile" / "skills"
        for target_home in (self.agents_home, self.workbuddy_home):
            for source_file in source.rglob("*"):
                if source_file.is_file():
                    installed_file = target_home / "skills" / source_file.relative_to(source)
                    self.assertEqual(installed_file.read_bytes(), source_file.read_bytes())
            manifest = json.loads((target_home / ".agents-profile-install.json").read_text(encoding="utf-8"))
            self.assertEqual(set(manifest["skills"]), {p.name for p in source.iterdir() if p.is_dir()})
        self.assertFalse(self.dsh_home.exists())

    def test_skips_optional_paths_that_are_files(self):
        for path in (self.codex_home, self.gemini_home, self.dsh_home, self.workbuddy_home):
            path.write_text("保留", encoding="utf-8")

        result = self.run_install("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        for path in (self.codex_home, self.gemini_home, self.dsh_home, self.workbuddy_home):
            self.assertEqual(path.read_text(encoding="utf-8"), "保留")

    def test_each_skills_destination_replaces_and_cleans_independently(self):
        self.dsh_home.mkdir()
        source = REPO_ROOT / "profile" / "skills"
        current_names = {p.name for p in source.iterdir() if p.is_dir()}
        replaced_name = sorted(current_names)[0]
        targets = ((self.agents_home, "agents-old"), (self.workbuddy_home, "workbuddy-old"))
        for target_home, tracked_name in targets:
            for name in ("agents-old", "workbuddy-old", "personal", replaced_name):
                directory = target_home / "skills" / name
                directory.mkdir(parents=True)
                (directory / "local-extra.txt").write_text("保留或替换", encoding="utf-8")
            (target_home / ".agents-profile-install.json").write_text(
                json.dumps({"skills": [tracked_name, replaced_name], "created_at": tracked_name}),
                encoding="utf-8",
            )

        result = self.run_install("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.dsh_home / "AGENTS.md").read_bytes(),
            (REPO_ROOT / "profile" / "dsh-global-rules.md").read_bytes(),
        )
        for target_home, tracked_name in targets:
            self.assertFalse((target_home / "skills" / tracked_name).exists())
            self.assertFalse((target_home / "skills" / replaced_name / "local-extra.txt").exists())
            for untracked in {"agents-old", "workbuddy-old", "personal"} - {tracked_name}:
                self.assertEqual(
                    (target_home / "skills" / untracked / "local-extra.txt").read_text(encoding="utf-8"),
                    "保留或替换",
                )
            manifest = json.loads((target_home / ".agents-profile-install.json").read_text(encoding="utf-8"))
            self.assertEqual(set(manifest["skills"]), current_names)
            self.assertEqual(manifest["created_at"], tracked_name)

    def prepare_linked_skill(self, link, private):
        private.mkdir(parents=True)
        marker = private / "local.txt"
        marker.write_text("保留", encoding="utf-8")
        link.parent.mkdir(parents=True, exist_ok=True)
        link_directory(link, private)
        return marker

    def test_cleanup_removes_only_the_manifest_link_in_both_installers(self):
        for script, option, home, manifest in (
            (INSTALL_PATH, "--agents-home", self.agents_home, installer.MANIFEST_NAME),
            (CLEANUP_PATH, "--codex-home", self.codex_home, ".codex-profile-install.json"),
        ):
            with self.subTest(script=script):
                link = home / "skills" / "retired"
                marker = self.prepare_linked_skill(link, link.parent / "private")
                (home / manifest).write_text('{"skills":["retired"]}', encoding="utf-8")
                for flag in ("--dry-run", "--yes"):
                    result = subprocess.run(
                        [sys.executable, str(script), option, str(home), flag],
                        capture_output=True, text=True, encoding="utf-8",
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(str(link), result.stdout)
                    self.assertNotIn(str(marker.parent), result.stdout)
                    self.assertEqual(marker.read_text(encoding="utf-8"), "保留")
                    self.assertEqual(os.path.lexists(link), flag == "--dry-run")

    def test_redirected_skills_root_is_rejected_before_writing(self):
        self.prepare_optional_targets()
        self.prepare_linked_skill(self.agents_home / "skills", self.root / "other")
        before = self.snapshot()
        for flag in ("--dry-run", "--yes"):
            result = self.run_install(flag)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(self.agents_home / "skills"), result.stderr)
            self.assertEqual(self.snapshot(), before)

    def test_invalid_manifest_names_cannot_address_parent_or_drive(self):
        self.agents_home.mkdir()
        manifest = self.agents_home / ".agents-profile-install.json"
        for name in ("", ".", "..", "../outside", "a/b", r"a\b", "C:local", ".. ", "feat.", "a\0b"):
            with self.subTest(name=name):
                manifest.write_text(json.dumps({"skills": [name]}), encoding="utf-8")
                result = self.run_install("--dry-run")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Invalid skill names", result.stderr)

    def test_cleanup_cannot_remove_replacement_after_case_only_rename(self):
        skills = self.agents_home / "skills"
        (skills / "FEAT").mkdir(parents=True)
        (self.agents_home / installer.MANIFEST_NAME).write_text('{"skills":["FEAT"]}', encoding="utf-8")
        result = self.run_install("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((skills / "feat" / "SKILL.md").is_file())
        self.assertNotIn("FEAT", os.listdir(skills))

    def prepare_replacement(self):
        source = self.root / "source"
        target = self.agents_home / "skills" / "example"
        for directory, content in ((source, "新版"), (target, "旧版")):
            directory.mkdir(parents=True)
            (directory / "SKILL.md").write_text(content, encoding="utf-8")
        return source, target

    def test_failed_copy_preserves_old_skill_and_cleans_partial_files(self):
        source, target = self.prepare_replacement()
        before = self.snapshot()

        def partial_copy(src, dst):
            dst.mkdir()
            (dst / "partial").write_text("未完成", encoding="utf-8")
            raise OSError("disk full")

        with patch("shutil.copytree", side_effect=partial_copy), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(OSError, "disk full"):
                installer.replace_directory(source, target, dry_run=False)
        self.assertEqual(self.snapshot(), before)

    def test_failed_switch_restores_previous_directory(self):
        source, target = self.prepare_replacement()
        before = self.snapshot()
        rename = os.rename
        blocked = True

        def fail_first_switch(src, dst):
            nonlocal blocked
            if Path(dst) == target and blocked:
                blocked = False
                raise PermissionError("locked")
            return rename(src, dst)

        with patch("os.rename", side_effect=fail_first_switch), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(PermissionError, "locked"):
                installer.replace_directory(source, target, dry_run=False)
        self.assertEqual(self.snapshot(), before)

    def test_failed_rollback_preserves_and_reports_backup(self):
        source, target = self.prepare_replacement()
        rename = os.rename

        def block_destination(src, dst):
            if Path(dst) == target:
                raise PermissionError("locked")
            return rename(src, dst)

        with patch("os.rename", side_effect=block_destination), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                installer.replace_directory(source, target, dry_run=False)
        [saved] = target.parent.rglob("SKILL.md")
        self.assertEqual(saved.read_text(encoding="utf-8"), "旧版")
        self.assertIn(str(saved.parent), str(error.exception))

    @unittest.skipUnless(os.name == "nt", "Windows 只读文件")
    def test_readonly_old_file_does_not_interrupt_install(self):
        skills = self.agents_home / "skills"
        for name in ("feat", "node-http-fetch"):
            old = skills / name / "old.txt"
            old.parent.mkdir(parents=True)
            old.write_text("旧版", encoding="utf-8")
            old.chmod(stat.S_IREAD)
        manifest = self.agents_home / installer.MANIFEST_NAME
        manifest.write_text('{"skills":["feat","node-http-fetch"]}', encoding="utf-8")

        result = self.run_install("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((skills / "feat" / "SKILL.md").is_file())
        self.assertFalse((skills / "node-http-fetch").exists())
        self.assertIn("call-http-api", json.loads(manifest.read_text(encoding="utf-8"))["skills"])
        self.assertFalse(list(skills.glob(".profile-*")))

    def test_locked_backup_warns_and_install_updates_manifest(self):
        skills = self.agents_home / "skills"
        (skills / "feat").mkdir(parents=True)
        args = ["install.py", "--agents-home", str(self.agents_home), "--yes"]
        with patch.object(sys, "argv", args), patch.object(installer, "remove_entry", side_effect=PermissionError("locked")):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as warnings:
                installer.main()

        [backup] = skills.glob(".profile-*/old")
        self.assertIn(str(backup.parent), warnings.getvalue())
        self.assertTrue((skills / "feat" / "SKILL.md").is_file())
        manifest = json.loads((self.agents_home / installer.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertIn("feat", manifest["skills"])

    def test_replacing_link_preserves_private_directory(self):
        target = self.agents_home / "skills" / "feat"
        marker = self.prepare_linked_skill(target, self.root / "private")
        result = self.run_install("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(target.resolve(), target)
        self.assertTrue((target / "SKILL.md").is_file())
        self.assertEqual(marker.read_text(encoding="utf-8"), "保留")

    def test_failed_manifest_write_keeps_previous_contents(self):
        self.agents_home.mkdir()
        manifest = self.agents_home / ".agents-profile-install.json"
        manifest.write_text('{"skills":["old"]}', encoding="utf-8")
        before = self.snapshot()
        with patch("json.dump", side_effect=OSError("disk full")), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(OSError, "disk full"):
                installer.write_manifest(manifest, {"new"}, {}, dry_run=False)
        self.assertEqual(self.snapshot(), before)

    def test_dry_run_lists_optional_operations_without_writing(self):
        self.prepare_optional_targets()
        before = self.snapshot()

        result = self.run_install("--dry-run")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(self.codex_home / "AGENTS.md"), result.stdout)
        self.assertIn(str(self.gemini_home / "GEMINI.md"), result.stdout)
        self.assertIn(str(self.dsh_home / "AGENTS.md"), result.stdout)
        self.assertIn(str(self.workbuddy_home / "skills"), result.stdout)
        self.assertIn(f"remove removed skill {self.workbuddy_home / 'skills' / 'removed-skill'}", result.stdout)
        self.assertIn(str(self.workbuddy_home / ".agents-profile-install.json"), result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_declining_confirmation_preserves_all_targets(self):
        self.prepare_optional_targets()
        before = self.snapshot()

        result = self.run_install(input_text="no\n")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(self.codex_home / "AGENTS.md"), result.stdout)
        self.assertIn(str(self.gemini_home / "GEMINI.md"), result.stdout)
        self.assertIn(str(self.dsh_home / "AGENTS.md"), result.stdout)
        self.assertIn(str(self.workbuddy_home / "skills"), result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_invalid_workbuddy_manifest_aborts_before_any_write(self):
        self.prepare_optional_targets()
        (self.workbuddy_home / ".agents-profile-install.json").write_text("{", encoding="utf-8")
        before = self.snapshot()

        result = self.run_install("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Invalid install manifest", result.stderr)
        self.assertEqual(self.snapshot(), before)


class CleanupConfirmationTest(unittest.TestCase):
    def test_cleanup_requires_confirmation_before_deleting(self):
        with tempfile.TemporaryDirectory() as codex_home:
            home = Path(codex_home)
            skill_dir = home / "skills" / "example"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text("example", encoding="utf-8")
            manifest = home / ".codex-profile-install.json"
            manifest.write_text('{"skills": ["example"]}', encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(CLEANUP_PATH), "--codex-home", codex_home],
                input="no\n",
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(skill_dir.is_dir())
            self.assertTrue(manifest.is_file())


if __name__ == "__main__":
    unittest.main()
