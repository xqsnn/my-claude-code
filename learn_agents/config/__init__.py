"""
learn_agents.config
====================
配置子包，统一管理以下内容：

  settings.py  → 环境变量、API 客户端常量
  __init__.py  → 对外暴露统一接口（from learn_agents.config import ...）
"""

from learn_agents.config.settings import (
    MODEL_NAME,
    ANTHROPIC_CLIENT,
    COMPACT_THRESHOLD
)

__all__ = [
    "MODEL_NAME",
    "ANTHROPIC_CLIENT",
    "COMPACT_THRESHOLD"
]
