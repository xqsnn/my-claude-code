import time
import uuid
from pathlib import Path
import json
from typing import Optional

from learn_agents import logger


class MessageBus:
    def __init__(self, inbox_dir: Path):
        self.dir = inbox_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.shutdown_requests = {}
        self.plan_requests = {}

    def send_message(self, sender: str, receiver: str, content: str, msg_type: Optional[str] = "message", addition: Optional[dict] = None):
        """
        向指定agent信箱发送消息
        """
        receiver_path = self.dir / ( "inbox/" + receiver + ".jsonl")
        msg = {
            "msg_type": "message" if msg_type == "message" else msg_type,
            "sender": sender,
            "receiver": receiver,
            "content": content,
            "timestamp": int(time.time())
        }
        if addition:
            msg.update(addition)
        try:
            with open(receiver_path, "a",encoding="utf-8") as f:
                f.write(json.dumps(msg) + "\n")
                f.close()
        except Exception as e:
            return f"send fail, {e}"
        logger.info(f"*{sender}* send to *{receiver}* success, *{content}*")

        from learn_agents.team.team_manager import run_spawn_existing
        if receiver != "leader":
            run_spawn_existing(receiver, prompt="complete your task")
        return f"send to {receiver} success"

    def read_inbox(self, name: str):
        """
        读取某个agent信箱的消息
        """
        inbox_path = self.dir / f"inbox/{name}.jsonl"
        if not inbox_path.exists():
            return None
        messages = []
        content = inbox_path.read_text().strip().splitlines()
        if not content:
            return None
        for line in content:
            if line:
                messages.append(json.loads(line))
        inbox_path.write_text("")
        logger.info(f"read *{name}* inbox success, content: *{messages}*")
        return messages

    def broadcast(self, sender: str, content: str, teammates: list):
        """
        广播消息
        """
        from learn_agents.team.team_manager import run_get_teammate_names
        teammates_names = run_get_teammate_names()
        count = 0
        non_exist_teammates = ""
        for teammate in teammates:
            if teammate not in teammates_names:
                non_exist_teammates += f"{teammate}  "
                continue
            if teammate != sender:
                self.send_message(sender, teammate, content)
                count += 1
        logger.info(f"*{sender}* broadcast success, *{content}*")
        if non_exist_teammates:
            return f"broadcast to {count} team members, *{non_exist_teammates} not found*"
        return f"broadcast to {count} team members"


message_bus = MessageBus(Path(__file__).parent)