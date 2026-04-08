"""
learn_agents.capabilities
==========================
Agent 能力模块包。

包含具有复杂状态或高阶逻辑的 Agent 能力：
  - background  : 后台异步任务管理
  - compact     : 会话压缩（micro / auto）
  - skills      : 技能加载与查询
  - task        : 任务图管理（create / update / query）
  - todo        : 简单 TODO 列表管理

与 tools/ 的区别：
  tools/        → 纯文件系统 / shell 操作，无状态，依赖少
  capabilities/ → Agent 高阶能力，有状态单例，可能依赖 LLM / 文件系统
"""

__all__ = []
