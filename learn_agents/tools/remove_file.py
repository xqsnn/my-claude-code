"""remove_file 工具：删除指定文件。"""

from pathlib import Path

from learn_agents.tools import safe_path


def run_remove_file(path: str | Path) -> str:
    try:
        file_path = safe_path(path)
        if not file_path.exists():
            return f"File {file_path} was not found"
        file_path.unlink()
        return f"File {file_path} was removed successfully"
    except Exception as e:
        return f"run_remove_file Error: {e}"