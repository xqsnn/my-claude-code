from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional
import time


class TaskStatus(str, Enum):
    pending = "pending"
    running = "running"
    finished = "finished"
    failed = "failed"


@dataclass
class Task:

    task_id: str
    title: str
    description: str

    assigned_to: Optional[str] = None
    created_by: str = "leader"

    worktree: str = ""
    status: TaskStatus = TaskStatus.pending

    parents: List[str] = field(default_factory=list)
    children: List[str] = field(default_factory=list)

    retry_count: int = 0
    max_retries: int = 2

    create_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None

    result: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self):
        return {
            **self.__dict__,
            "status": self.status.value
        }

    @staticmethod
    def from_dict(data):
        data["status"] = TaskStatus(data["status"])
        return Task(**data)