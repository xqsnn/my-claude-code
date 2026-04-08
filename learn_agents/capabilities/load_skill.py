"""
agent_creator：将 Agent 创建能力封装为可调用工具。

职责：
  - 列出当前所有可用的 skills（供 LLM 在规划时参考）
  - 根据 LLM 的指令按 skill 组合动态创建新 Agent，并注册到全局 agent_pool
  - 提供 "get_pool_status" 查询当前 pool 内所有 agent 的状态摘要

设计思路：
  Agent 运行时可将 "create_agent" 作为普通工具调用：
    1. LLM 先调用 list_available_skills() 了解有哪些 skill
    2. LLM 再调用 create_agent(name, skills, description, tags) 按需创建并注册
    3. LLM 可调用 run_agent(name, task) 使用已注册的 agent 执行子任务
    4. LLM 可调用 pool_status() 随时查看当前池内所有 agent

注意：
  - 创建的 Agent 实例存活在内存中（agent_pool）
  - AgentPool 的配置可以持久化到磁盘（见 agent_pool.py）
"""

from __future__ import annotations
import json

from learn_agents import logger
from learn_agents.capabilities.skills import skill_loader



# ---------------------------------------------------------------------------
# 工具实现函数
# ---------------------------------------------------------------------------

def run_list_available_skills() -> str:
    """
    列出当前所有可用的 skills 及其描述。

    LLM 在决定创建什么 Agent 之前，应先调用此工具了解有哪些能力可用。

    Returns:
        JSON 字符串，格式：
        {
          "skills": [
            {"name": "code-review", "description": "...", "tags": "...", "path": "..."},
            ...
          ]
        }
    """
    skills = skill_loader.skills
    if not skills:
        return json.dumps({"skills": [], "message": "No skills found."}, ensure_ascii=False)

    result = []
    for name, skill in skills.items():
        result.append({
            "name": name,
            "description": skill.meta.get("description", "No description"),
            "tags": skill.meta.get("tags", ""),
            "path": skill.path,
        })

    logger.info(f"[AgentCreator] list_available_skills: {[s['name'] for s in result]}")
    return json.dumps({"skills": result}, ensure_ascii=False, indent=2)
