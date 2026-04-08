"""
skills_tool：技能加载与查询工具。

层级设计：
  - get_descriptions()  → 返回所有技能的简短描述，注入 system prompt
  - get_content(name)   → 返回指定技能的完整内容，作为 tool_result 返回
"""

from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Any
import re

from learn_agents.tools import WORKDIR
from learn_agents import logger

@dataclass
class Skill:
    meta: Dict[str, Any]
    body: str
    path: str


SKILLS_DIR: Path = WORKDIR / "skills"


class SkillLoader:
    def __init__(self, skills_dir: Path):
        self.skills_dir = skills_dir
        self.skills: Dict[str, Skill] = {}
        self._load_all()

    def _load_all(self):
        """初始化时扫描并加载所有 SKILL.md 文件。"""
        if not self.skills_dir.exists():
            logger.warning(f"Skill.md file not found, not loading: {self.skills_dir}")
            return
        for f in sorted(self.skills_dir.rglob("SKILL.md")):
            text = f.read_text(encoding="utf-8")
            meta, body = self._parse_frontmatter(text)
            name = meta.get("name", f.parent.name)
            self.skills[name] = Skill(meta=meta, body=body, path=str(f))
        logger.info(f"Skill.md loaded: {self.skills_dir}")

    def _parse_frontmatter(self, text: str) -> tuple[dict, str]:
        """解析 YAML frontmatter（--- 分隔符之间的内容）。"""
        match = re.match(r"^---\n(.*?)\n---\n(.*)", text, re.DOTALL)
        if not match:
            return {}, text
        meta = {}
        for line in match.group(1).strip().splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                meta[key.strip()] = val.strip()
        return meta, match.group(2).strip()

    def get_descriptions(self) -> str:
        """返回所有技能的简短描述列表，用于注入 system prompt。"""
        if not self.skills:
            return "(no skills available)"
        lines = []
        for name, skill in self.skills.items():
            desc = skill.meta.get("description", "No description")
            tags = skill.meta.get("tags", "")
            line = f"  - {name}: {desc}"
            if tags:
                line += f" [{tags}]"
            lines.append(line)
        return "\n".join(lines)

    def get_content(self, name: str) -> str:
        """返回指定技能的完整内容，用于 tool_result。"""
        skill = self.skills.get(name)
        if not skill:
            return f"Error: Unknown skill '{name}'. Available: {', '.join(self.skills.keys())}"
        return f'<skill name="{name}">\n{skill.body}\n</skill>'


# 模块级单例，供全局使用
skill_loader = SkillLoader(skills_dir=SKILLS_DIR)


def run_get_skills_content(name: str) -> str:
    """工具入口：获取指定 skill 的详细内容。"""
    if name not in skill_loader.skills:
        available = ", ".join(skill_loader.skills.keys())
        return f"Skill '{name}' not found. Available skills: {available}"
    try:
        return skill_loader.get_content(name)
    except Exception as e:
        return f"run_get_skills_content Error: {e}"