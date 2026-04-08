"""
learn_agents.config.settings
==============================
环境变量加载与核心常量定义。

初始化顺序：
  1. 加载 .env（dotenv）
  2. 读取 API 相关环境变量
  3. 初始化 Anthropic 客户端
  4. 组装工具列表（Tools + subagent_tool）
  5. 组装工具处理器映射表（TOOL_HANDLERS + subagent handler）
"""

import os
from dotenv import load_dotenv

load_dotenv(override=True)

# ---------------------------------------------------------------------------
# 工作目录
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# API / 模型配置
# ---------------------------------------------------------------------------
_BASE_URL: str | None = os.getenv("ANTHROPIC_BASE_URL")
MODEL_NAME: str = os.getenv("MODEL_ID", "claude-sonnet-4-5")

# 若配置了自定义 BASE_URL（本地代理），则清除官方鉴权 Token，避免冲突
if _BASE_URL and "ANTHROPIC_AUTH_TOKEN" in os.environ:
    del os.environ["ANTHROPIC_AUTH_TOKEN"]

# ---------------------------------------------------------------------------
# Anthropic 客户端（单例）
# ---------------------------------------------------------------------------
from anthropic import Anthropic
from langsmith.wrappers import wrap_anthropic

_raw_client = Anthropic(base_url=_BASE_URL)
ANTHROPIC_CLIENT = wrap_anthropic(_raw_client)

# 自动压缩会话阈值
COMPACT_THRESHOLD: int = 40000

