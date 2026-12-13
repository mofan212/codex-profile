"""校验每个 Skill 的元数据和显式触发声明。"""

import re
import tempfile
import unittest
from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = REPO_ROOT / "profile" / "skills"
FRONTMATTER_KEY = "disable-model-invocation"
POLICY_KEY = "allow_implicit_invocation"


def read_metadata(path, frontmatter=False):
    if not path.is_file():
        raise ValueError(f"缺少 {path}")
    text = path.read_text(encoding="utf-8-sig")
    if frontmatter:
        match = re.match(r"\A---\n(.*?)\n---(?:\n|$)", text, re.DOTALL)
        if not match or not text[match.end():].strip():
            raise ValueError(f"{path} 缺少 YAML frontmatter 或正文")
        text = match.group(1)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ValueError(f"{path} YAML 格式错误：{exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} 顶层必须为映射")
    return data


def require_text(mapping, key):
    value = mapping.get(key) if isinstance(mapping, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} 必须是非空字符串")
    return value


def validate_skill(directory):
    meta = read_metadata(directory / "SKILL.md", frontmatter=True)
    config = read_metadata(directory / "agents" / "openai.yaml")
    if require_text(meta, "name") != directory.name:
        raise ValueError("SKILL.md 的 name 与目录名不一致")
    require_text(meta, "description")
    for key in ("display_name", "short_description", "default_prompt"):
        require_text(config.get("interface"), key)

    policy = config.get("policy", {})
    if not isinstance(policy, dict):
        raise ValueError("openai.yaml 的 policy 必须为映射")
    disabled = meta.get(FRONTMATTER_KEY, False)
    implicit = policy.get(POLICY_KEY, True)
    if not isinstance(disabled, bool) or not isinstance(implicit, bool):
        raise ValueError(f"{FRONTMATTER_KEY} 和 {POLICY_KEY} 必须为布尔值")
    if disabled == implicit:
        raise ValueError(f"触发策略冲突，{FRONTMATTER_KEY}={disabled}，{POLICY_KEY}={implicit}")


def collect_policy_violations(skills_root):
    violations = []
    for directory in sorted(skills_root.iterdir()):
        if directory.is_dir():
            try:
                validate_skill(directory)
            except ValueError as exc:
                violations.append(f"{directory.name}: {exc}")
    return violations


class SkillInvocationPolicyTest(unittest.TestCase):
    def test_missing_openai_yaml_cannot_hide_a_manual_skill(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skill = root / "manual"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                "---\nname: manual\ndescription: 手动测试\ndisable-model-invocation: true\n---\n正文",
                encoding="utf-8",
            )
            self.assertIn("openai.yaml", "\n".join(collect_policy_violations(root)))

    def test_repository_skills_declare_consistent_invocation_policy(self):
        self.assertEqual(collect_policy_violations(SKILLS_ROOT), [])


if __name__ == "__main__":
    unittest.main()
