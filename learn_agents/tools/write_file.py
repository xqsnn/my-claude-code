"""write_file 工具：将内容写入新文件（不覆盖已有文件）。"""

from pathlib import Path

from learn_agents.tools import safe_path


def run_write_file(path: str | Path, content: str) -> str:
    try:
        file_path = safe_path(path)
        if file_path.exists():
            return f"File {file_path} already exists"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return f"File {file_path} was written successfully, total {len(content)} bytes written"
    except Exception as e:
        return f"run_write_file Error: {e}"