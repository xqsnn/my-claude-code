"""edit_file 工具：替换文件中指定文本。"""

from pathlib import Path
from learn_agents.tools import safe_path


def run_edit_file(path: str | Path, old_text: str, new_text: str) -> str:
    try:
        file_path = safe_path(path)
        content = file_path.read_text(encoding="utf-8")
        if old_text not in content:
            return f"File {file_path} does not contain the specified old_text"
        file_path.write_text(content.replace(old_text, new_text, 1), encoding="utf-8")
        return f"File {file_path} was edited successfully"
    except Exception as e:
        return f"run_edit_file Error: {e}"
