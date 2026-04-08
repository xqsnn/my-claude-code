from dataclasses import dataclass, field
from typing import Dict, List
import time
from learn_agents.tasks.task import Task
from enum import Enum

class TaskBoardStatus(Enum):
    planning = "planning"
    running = "running"
    finished = "finished"
    failed = "failed"
    blocked = "blocked"

@dataclass
class TaskBoard:

    goal: str = ""
    status: str = ""

    task_stats: dict = field(default_factory=lambda: {
        "total": 0,
        "pending": 0,
        "running": 0,
        "finished": 0,
        "failed": 0
    })

    create_at: float = field(default_factory=time.time)
    update_at: float = field(default_factory=time.time)

    tasks: Dict[str, "Task"] = field(default_factory=dict)

    events: List[dict] = field(default_factory=list)

