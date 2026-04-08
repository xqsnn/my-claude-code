KEEP_RECENT = 3
KEEP_LEN = 200
from learn_agents.tools import WORKDIR
from learn_agents import logger

TRANSCRIPT_DIR = WORKDIR.joinpath("context_compact_transcripts")

class Compact_Manager():

    def estimate_tokens(self, messages: list) -> int:
        """计算 token"""
        return len(str(messages)) // 4

    # Layer 1：微压缩。每次调用LLM之前，精简前几次的tools调用结果，只保留最后几次的tool完整结果
    def micro_compact(self, messages: list) -> list:

        # 先建立 id → name 映射
        tool_name_map = _build_tool_name_map(messages)
        tool_results = collect_tool_results(messages)

        if len(tool_results) <= KEEP_RECENT:
            return messages

        # 旧 tool result（保留最近 KEEP_RECENT 条不动）
        old_results = tool_results[:-KEEP_RECENT]

        for msg_index, part_index, part in old_results:

            content = part.get("content", "")

            if isinstance(content, str) and len(content) > KEEP_LEN:
                tool_use_id = part.get("tool_use_id", "")
                tool_name = tool_name_map.get(tool_use_id, "tool")
                part["content"] = f"Previous tool [{tool_name}] result truncated: " + content[:KEEP_LEN]

        return messages

    # 对话历史超过一定阈值存磁盘后LLM提取摘要
    def auto_compact(self, messages: list) -> list:
        """
        自动压缩对话历史：
        1. 将 messages 写入磁盘（TRANSCRIPT_DIR/transcripts_时分秒）
        2. 调用 LLM 提取摘要
        3. 返回压缩后的 messages
        """
        import json
        from datetime import datetime
        from learn_agents.config import ANTHROPIC_CLIENT, MODEL_NAME

        # 1. 确保目录存在
        TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)

        # 2. 生成文件名：transcripts_时分秒（如 143052）
        time_str = datetime.now().strftime("%H%M%S")
        filename = f"transcripts_{time_str}"
        transcript_path = TRANSCRIPT_DIR / filename

        # 3. 将 messages 写入磁盘（JSON 格式）
        with open(transcript_path, "w", encoding="utf-8") as f:
            json.dump(messages, f, ensure_ascii=False, indent=2)
        logger.info(f"[Auto-compact transcripts saved: {transcript_path}]")
        # 4. 调用 LLM 进行压缩
        conversation_text = json.dumps(messages, default=str)[:80000]
        compact_messages = [{"role": "user", "content":
            "Summarize this conversation for continuity. Include: "
            "1) What was accomplished, 2) Current state, 3) Key decisions made. "
            "Be concise but preserve critical details.\n\n" + conversation_text}]

        with ANTHROPIC_CLIENT.messages.stream(
            model=MODEL_NAME,
            messages=compact_messages,
            max_tokens=2000,
        ) as stream:
            summary = stream.get_final_text()

        # 6. 替代原有对话信息
        return [
            {"role": "user", "content": f"[Conversation compressed. Transcript: {transcript_path}]\n\n{summary}"},
            {"role": "assistant", "content": "Understood. I have the context from the summary. Continuing."},
        ]



# 模块机单例
compact_manager = Compact_Manager()



def _build_tool_name_map(messages: list) -> dict:
    """
    扫描所有 assistant 消息，提取 tool_use block，
    返回 {tool_use_id: tool_name} 的映射表。
    """
    id_to_name = {}
    for msg in messages:
        if msg.get("role") != "assistant":
            continue
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            # block 可能是 dict（原始 JSON）或 SDK 对象（有 .type 属性）
            if isinstance(block, dict):
                if block.get("type") == "tool_use":
                    id_to_name[block["id"]] = block.get("name", "tool")
            else:
                # SDK ContentBlock 对象
                if getattr(block, "type", None) == "tool_use":
                    id_to_name[block.id] = getattr(block, "name", "tool")
    return id_to_name

def collect_tool_results(messages: list) -> list:
    """
    收集所有 user 消息中的 tool_result 条目。
    返回 [(msg_index, part_index, part_dict), ...]
    """
    results = []

    for msg_index, msg in enumerate(messages):

        if msg["role"] != "user":
            continue

        content = msg.get("content")

        if not isinstance(content, list):
            continue

        for part_index, part in enumerate(content):
            if isinstance(part, dict) and part.get("type") == "tool_result":
                results.append((msg_index, part_index, part))

    return results



