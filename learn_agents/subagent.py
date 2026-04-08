"""
subagent：子 Agent 执行模块。

职责：
  - 定义 subagent_tool（工具 schema，供 parent agent 注册使用）
  - 实现 run_subagent()（子 agent 主循环，隔离上下文，共享文件系统）

注意：本模块不导入 learn_agents.config，避免循环依赖。
     所需的 ANTHROPIC_CLIENT 和 MODEL_NAME 从环境变量直接读取。
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic

from learn_agents import logger
from learn_agents.capabilities.skills import skill_loader

load_dotenv(override=True)

# ---------------------------------------------------------------------------
# 子 Agent 独立初始化客户端（避免循环导入 config.settings）
# ---------------------------------------------------------------------------
_BASE_URL: str | None = os.getenv("ANTHROPIC_BASE_URL")
_MODEL_NAME: str = os.getenv("MODEL_ID", "claude-sonnet-4-5")

if _BASE_URL and "ANTHROPIC_AUTH_TOKEN" in os.environ:
    del os.environ["ANTHROPIC_AUTH_TOKEN"]

_CLIENT = Anthropic(base_url=_BASE_URL)

# ---------------------------------------------------------------------------
# 子 Agent 系统提示
# ---------------------------------------------------------------------------
_SUB_SYSTEM_PROMPT = (
    f"你是一个子 agent，当前工作目录位于：{Path.cwd().parent}。"
    f"严格按照主 agent 分配的任务执行，并在最后总结执行结果。"
    f"当前可用的 skills 有：\n{skill_loader.get_descriptions()}"
)

# ---------------------------------------------------------------------------
# 工具 Schema（供 parent agent 注册）
# ---------------------------------------------------------------------------
subagent_tool = {
    "name": "subagent",
    "description": (
        "开启一个新的子 agent 执行任务。"
        "子 agent 只返回执行结果，不污染主 agent 上下文，不继承历史对话，但共享文件系统。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "prompt": {
                "type": "string",
                "description": "给子 agent 的详细任务描述"
            },
            "description": {
                "type": "string",
                "description": "任务的简短描述（仅用于日志展示）"
            },
        },
        "required": ["prompt"],
    },
}

# ---------------------------------------------------------------------------
# 子 Agent 主循环（最多迭代 30 次）
# ---------------------------------------------------------------------------
MAX_ITERATIONS = 30


def run_subagent(prompt: str) -> str:
    """启动子 agent，执行指定任务，返回最终结果字符串。"""

    from learn_agents.registry import Tools, TOOL_HANDLERS

    sub_messages = [{
        "role": "user",
        "content": f"你现在是一个子 agent，严格按照以下任务执行，最终返回执行结果：\n\n{prompt}"
    }]

    print(f"\033[33m[SubAgent 执行任务: {prompt[:40]}...]\033[0m")

    for _ in range(MAX_ITERATIONS):
        with _CLIENT.messages.stream(
                model=_MODEL_NAME,
                system=_SUB_SYSTEM_PROMPT,
                messages=sub_messages,
                tools=Tools,
                max_tokens=10000,
        ) as stream:
            for text in stream.text_stream:
                print(f"\033[33m{text}\033[0m", end="", flush=True)
            print()
            response = stream.get_final_message()

        def _block_to_dict(block):
            if isinstance(block, dict):
                return block
            if block.type == "text":
                return {"type": "text", "text": block.text}
            elif block.type == "tool_use":
                return {"type": "tool_use", "id": block.id, "name": block.name, "input": block.input}
            elif block.type == "tool_result":
                return {"type": "tool_result", "tool_use_id": block.tool_use_id, "content": block.content}
            return {"type": block.type}

        sub_messages.append({
            "role": "assistant",
            "content": [_block_to_dict(b) for b in response.content],
        })

        # 无工具调用则任务完成
        if response.stop_reason != "tool_use":
            break

        # 执行工具调用
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                logger.info(f"subagent tool_use: {block.name} | input: {block.input}")
                handler = TOOL_HANDLERS.get(block.name)
                output = handler(**block.input) if handler else f"unknown tool: {block.name}"
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(output),
                })

        sub_messages.append({"role": "user", "content": tool_results})

    # 返回最后一条消息内容
    last = sub_messages[-1]["content"]
    if isinstance(last, str):
        return f"SubAgent completed: {last}"
    return "SubAgent completed (last step was a tool call)"
