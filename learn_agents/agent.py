"""
agent：Parent Agent 主模块。

职责：
  - 定义 parent_agent()：主 agent 主循环（streaming 模式）
  - __main__ 入口：交互式命令行 REPL
"""
import json
from pathlib import Path
from learn_agents import logger
from learn_agents.capabilities.todo import todo_manager
from learn_agents.config import ANTHROPIC_CLIENT, MODEL_NAME, COMPACT_THRESHOLD
from learn_agents.capabilities.compact import compact_manager
from learn_agents.capabilities.skills import skill_loader
from learn_agents.capabilities.background import background_manager
from learn_agents.registry import filter_tools

AGENT_NAME = "Leader"

# ---------------------------------------------------------------------------
# 系统提示
# ---------------------------------------------------------------------------
_SYSTEM_PROMPT = (
    f"你是一个leader agent，当前工作目录位于：{Path.cwd().parent}。"
    f"当前可用的 skills 有：\n{skill_loader.get_descriptions()}，你的inbox有消息时会自动给你推送，不用自己查询。"
)

logger.info(f"System prompt initialized. Skills:\n{skill_loader.get_descriptions()}")

# ---------------------------------------------------------------------------
# Parent Agent 主循环
# ---------------------------------------------------------------------------
_TODO_REMINDER_THRESHOLD = 3  # 超过此轮数未更新 to do 则发送提醒


def agent_loop(messages: list) -> list:
    """
    agent 主循环。

    Args:
        messages: 对话历史列表（role/content 格式）

    Returns:
        更新后的对话历史列表
    """

    tools, tool_handlers = filter_tools(excluded=["shutdown_response", "plan_request"])
    rounds_without_todo = 0

    while True:

        # read leader mailbox
        messages[:] = read_leader_inbox(messages)

        # compact
        messages[:] = compact_message(messages)

        # 后台异步任务通知队列
        messages[:] = get_background_task_result(messages)


        print(f"[{AGENT_NAME}] ", end="", flush=True)

        with ANTHROPIC_CLIENT.messages.stream(
                model=MODEL_NAME,
                system=_SYSTEM_PROMPT,
                messages=messages,
                tools=tools,
                max_tokens=50000,
        ) as stream:
            for text in stream.text_stream:
                print(text, end="", flush=True)
            print()
            response = stream.get_final_message()

        messages.append({
            "role": "assistant",
            "content": _serialize_content(response.content),  # SDK 对象 → 纯 dict
        })


        # 无工具调用，agent 完成本轮任务
        if response.stop_reason != "tool_use":
            return messages

        # 执行工具调用
        tool_results = []
        used_todo = False

        for block in response.content:
            if block.type != "tool_use":
                continue
            logger.info(f"[tool_use start] {block.name} | input: {block.input}")
            handler = tool_handlers.get(block.name)
            try:
                output = handler(**block.input) if handler else f"unknown tool: {block.name}"
            except Exception as e:
                output = f"Error: {e}"
            if block.name == "todo_tool":
                used_todo = True
            tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(output),})
            logger.info(f"[tool_use end] {block.name} | tool_use_id: {block.id} | result:\n {str(output)}")

        rounds_without_todo = 0 if used_todo else rounds_without_todo + 1
        if todo_manager.has_open_items() and rounds_without_todo >= 3:
            messages.insert(0, {"type": "text", "text": "<reminder>Update your todos.</reminder>"})
        messages.append({
            "role": "user",
            "content": tool_results,
        })


def _serialize_content(content) -> list:
    """
    将 Anthropic SDK 返回的 response.content（SDK 对象列表）
    转换为纯 dict 列表，确保 messages 始终 JSON 可序列化。

    支持的 block 类型：
      - TextBlock / ParsedTextBlock  →  {"type": "text", "text": ...}
      - ToolUseBlock                 →  {"type": "tool_use", "id": ..., "name": ..., "input": ...}
      - 其他未知类型                 →  {"type": ..., "raw": str(...)}
    """
    result = []
    for block in content:
        block_type = getattr(block, "type", None)
        if block_type == "tool_use":
            result.append({
                "type": "tool_use",
                "id": block.id,
                "name": block.name,
                "input": block.input,
            })
        elif block_type == "text":
            result.append({
                "type": "text",
                "text": block.text,
            })
        elif isinstance(block, dict):
            # 已经是纯 dict，直接保留（用于已序列化的内容）
            result.append(block)
        else:
            # 兜底：未知类型转字符串，不丢数据
            result.append({
                "type": getattr(block, "type", "unknown"),
                "raw": str(block),
            })
    return result

def compact_message(messages: list) -> list:
    # 每轮对话都压缩 tool result
    messages = compact_manager.micro_compact(messages)

    # 当前会话超过阈值则调用 LLM 压缩会话
    current_token = compact_manager.estimate_tokens(messages)
    if current_token > COMPACT_THRESHOLD:
        messages = compact_manager.auto_compact(messages)
        logger.info(f"[LLM compact completed] current token: {current_token} | COMPACT_THRESHOLD: {COMPACT_THRESHOLD}")
    return messages

def read_leader_inbox(messages: list) -> list:
    from learn_agents.team.message_bus import message_bus
    leader_msgs = message_bus.read_inbox("leader")
    if leader_msgs:
        messages.append({
            "role": "assistant",
            "content": f"<inbox>{json.dumps(leader_msgs, indent=2)}</inbox>"
        })
        messages.append({"role": "user", "content": f"attention leader inbox messages"})
    return messages

def get_background_task_result(messages: list) -> list:
    background_notification_queue = background_manager.get_notification_queue()
    if background_notification_queue:
        logger.info(f"[background notification]: {t.get('id')})" for t in background_notification_queue)
        notify_content = "\n".join(
            f"task_id: {t.get('id')}, {t.get('command')},{t.get('status')},{t.get('result')}" for t in
            background_notification_queue)
        messages.append({"role": "user", "content": f"<background-results>\n{notify_content}\n</background-results>"})
        messages.append({"role": "assistant", "content": "注意后台异步任务的执行结果"})
    return messages

if __name__ == "__main__":
    HISTORY_LIMIT = 20
    history = []

    while True:
        try:
            query = input(">> ")
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

        if query.strip() in ("q", "exit", "quit"):
            break

        history.append({"role": "user", "content": query})

        try:
            history = agent_loop(history)
        except Exception as e:
            logger.error(f"Agent error: {e}", exc_info=True)

        # 保留最近 N 条历史，避免上下文过长

        history = history[-HISTORY_LIMIT:]

