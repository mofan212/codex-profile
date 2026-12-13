"""核对本地 Skill 列表、文档引用和提示词场景。"""

import json
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "profile" / "skills"
MARKDOWN = MarkdownIt().enable("table")


def markdown_references(path):
    text = path.read_text(encoding="utf-8-sig")
    if path.name == "SKILL.md":
        # 只解析正文，保留行号以便定位失效链接。
        text = re.sub(r"\A---\n.*?\n---\n", lambda m: "\n" * m[0].count("\n"), text, count=1, flags=re.S)
    tokens = MARKDOWN.parse(text)
    anchors = set()
    links = []
    for i, block in enumerate(tokens):
        if block.type != "inline":
            continue
        if i and tokens[i - 1].type == "heading_open":
            title = "".join(t.content for t in block.children if t.type in ("text", "code_inline"))
            slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
            anchor = slug
            suffix = 0
            while anchor in anchors:
                suffix += 1
                anchor = f"{slug}-{suffix}"
            anchors.add(anchor)
        for token in block.children:
            if token.type in ("link_open", "image"):
                href = token.attrGet("href" if token.type == "link_open" else "src")
                links.append((block.map[0] + 1, href))
    return anchors, links


class SkillAssetsTest(unittest.TestCase):
    def test_readme_lists_each_local_skill_once(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.partition("\n# Skill 列表\n")[2].partition("\n# ")[0]
        rows = re.findall(r"^\| *`([^`\n]+)` *\|([^|\n]+)\|", section, re.MULTILINE)
        listed = [name for name, kind in rows if kind.strip() != "外部依赖"]
        self.assertTrue(listed, "未找到 README 中的本地 Skill 列表")
        self.assertCountEqual(listed, [d.name for d in SKILLS.iterdir() if d.is_dir()])

    def test_prompt_suites_have_valid_cases_and_unique_ids(self):
        suites = sorted((ROOT / "tests" / "skills").glob("*/test-prompts.json"))
        self.assertTrue(suites)
        for suite in suites:
            with self.subTest(suite=suite):
                self.assertTrue((SKILLS / suite.parent.name / "SKILL.md").is_file())
                cases = json.loads(suite.read_text(encoding="utf-8"))
                self.assertIsInstance(cases, list)
                self.assertTrue(cases)
                seen = set()
                for index, case in enumerate(cases, 1):
                    with self.subTest(case=index):
                        self.assertIsInstance(case, dict)
                        for key in ("id", "prompt", "expected"):
                            self.assertIsInstance(case.get(key), str, key)
                            self.assertTrue(case[key].strip(), key)
                        case_id = case["id"].strip()
                        self.assertNotIn(case_id, seen)
                        seen.add(case_id)

    def test_skill_links_and_heading_anchors(self):
        anchors = {}
        links = []
        for path in SKILLS.rglob("*.md"):
            anchors[path], references = markdown_references(path)
            for line, href in references:
                links.append((path, line, href))

        for source, line, href in links:
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            with self.subTest(source=source, line=line, href=href):
                target = (source.parent / unquote(url.path)).resolve() if url.path else source
                self.assertTrue(target.exists(), f"引用目标不存在 {target}")
                if url.fragment and target.suffix == ".md":
                    self.assertIn(unquote(url.fragment), anchors[target])
