"""read_file 工具：读取文件内容，支持行数限制。"""

from pathlib import Path
from typing import Optional

from learn_agents.tools import safe_path


def run_read_file(path: str | Path, limit: Optional[int] = None) -> str:
    try:
        file_path = safe_path(path)
        content = file_path.read_text(encoding="utf-8")
        lines = content.splitlines()
        if limit and limit < len(lines):
            lines = lines[:limit] + [f"... ({len(lines) - limit} lines remain)"]
        return "\n".join(lines)[:50000]
    except Exception as e:
        return f"run_read_file Error: {e}"