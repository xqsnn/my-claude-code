import json
import os
import time
from learn_agents.tasks.task_board import TaskBoard


class TaskBoardStore:

    def __init__(self, path):
        self.path = path

    def save(self, board: TaskBoard):

        data = {
            "goal": board.goal,
            "status": board.status,
            "task_stats": board.task_stats,
            
            "create_at": board.create_at,
            "update_at": time.time(),

            "tasks": [
                task.to_dict()
                for task in board.tasks.values()
            ],

            "events": board.events
        }

        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load(self):

        if not os.path.exists(self.path):
            return TaskBoard()

        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)

        board = TaskBoard(
            goal=data.get("goal", ""),
            status=data.get("status", "running")
        )

        board.task_stats = data.get("task_stats", {})

        from .task import Task

        for t in data.get("tasks", []):
            task = Task.from_dict(t)
            board.tasks[task.task_id] = task

        board.events = data.get("events", [])

        return board