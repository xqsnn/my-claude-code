from enum import Enum
from dataclasses import dataclass


class TODO_STATUS(str, Enum):
    in_progress = "in_progress"
    completed = "completed"
    pending = "pending"


@dataclass
class TODO_ITEM:
    id: str
    text: str
    status: TODO_STATUS


class TODO_Manager:

    def __init__(self):
        self.items = []

    def update(self, items: list) -> str:

        if len(items) > 20:
            return "todo must less than 20"

        validated = []
        in_progress_num = 0

        for i, item in enumerate(items):

            try:
                status = TODO_STATUS(item["status"])
            except Exception:
                return "invalid todo status"

            text = str(item["text"]).strip()

            if not text:
                return f"id为：{item.get('id', i+1)} 的 todo 为空"

            if status == TODO_STATUS.in_progress:
                in_progress_num += 1

            validated.append({
                "id": item.get("id", str(i+1)),
                "text": text,
                "status": status
            })
        self.items = validated
        if in_progress_num > 1:
            return "不能同时处理超过 1 个todo"

        return self.render(validated)

    def render(self, validated):

        if len(validated) == 0:
            return "No todos"

        marker = {
            TODO_STATUS.completed: "completed[√]",
            TODO_STATUS.in_progress: "in_progress[>]",
            TODO_STATUS.pending: "pending[]",
        }

        lines = []

        for item in validated:
            lines.append(
                f"{marker[item['status']]} #{item['id']} : {item['text']}"
            )

        done = sum(1 for item in validated if item["status"] == TODO_STATUS.completed)

        lines.append(f"{done} / {len(validated)} todos done")

        return "\n".join(lines)

    def has_open_items(self) -> bool:
        return any(item.get("status") != TODO_STATUS.completed for item in self.items)

todo_manager = TODO_Manager()

def run_todo_tool(items: list) -> str:
    return todo_manager.update(items)