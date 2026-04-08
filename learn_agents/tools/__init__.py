"""
learn_agents.tools
==================
工具包初始化模块。

职责：
  - 定义 WORKDIR（工作目录），供各工具独立使用，无需依赖 config 模块，
    从而彻底消除 tools <-> config 之间的循环依赖。
  - 提供 safe_path 路径安全检查工具函数。
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)

# 工作目录：优先读取环境变量 WORKDIR，否则取项目根目录（learn_agents 的上两级）
_env_workdir = os.getenv("WORKDIR")
WORKDIR: Path = Path(_env_workdir).resolve() if _env_workdir else Path(__file__).resolve().parents[1]


def safe_path(p: str | Path, work_dir: Path = WORKDIR) -> Path:
    """将相对路径解析为绝对路径，并校验其必须在 work_dir 内（防路径穿越）。"""
    path = (work_dir / p).resolve()
    if not path.is_relative_to(work_dir):
        raise ValueError(f"Unsafe path detected: '{path}' is outside workdir '{work_dir}'")
    return path


__all__ = ["WORKDIR", "safe_path"]