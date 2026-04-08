import json
import threading
import time
from collections import defaultdict
from typing import List
from learn_agents.tasks.task import Task, TaskStatus
from learn_agents.tasks.task_board import TaskBoard, TaskBoardStatus
from learn_agents.tasks.task_store import TaskBoardStore
from learn_agents import logger


class TaskManager:

    def __init__(self, board: TaskBoard, store: TaskBoardStore):

        self.board = board
        self.store = store
        self._locks = defaultdict(threading.Lock)

    def create_task_board(self, goal: str):
        """
        goal: str, 任务目标
        创建任务面板
        """
        self.board.goal = goal
        self.board.status = TaskBoardStatus.planning.value
        self.board.create_at = time.time()
        self.board.events.append({
            "type": "create_task_board",
            "time": time.time()
        })
        logger.info("create task board")
        self._save()

    def create_task(self, task_id: str, title: str, description: str, parents: List[str] | None = None):
        """
        创建任务
        """
        if task_id in self.board.tasks:
            raise ValueError("task already exists")

        parents = parents or []

        for p in parents:
            if p not in self.board.tasks:
                raise ValueError(f"parent task {p} not found")

        task = Task(
            task_id=task_id,
            title=title,
            description=description,
            parents=parents
        )

        self.board.tasks[task_id] = task

        for p in parents:
            self.board.tasks[p].children.append(task_id)

        self._event("task_created", task_id)

        self._save()

    def scheduler_task(self, task_id: str, assigned_to: str):
        lock = self._locks[task_id]
        with lock:
            if task_id not in self.board.tasks:
                raise ValueError(f"task {task_id} does not exists")

            self.board.tasks[task_id].assigned_to = assigned_to

            self._event("task_assigned", task_id)
            logger.info(f"task {task_id} assigned to {assigned_to}")

            self._save()

    def start_task(self, task_id):

        task = self.board.tasks[task_id]

        task.status = TaskStatus.running
        task.started_at = time.time()

        self._event("task_started", task_id)

        self._save()

    def finish_task(self, task_id, result):

        task = self.board.tasks[task_id]

        task.status = TaskStatus.finished
        task.result = result
        task.finished_at = time.time()

        self._event("task_finished", task_id)

        self._save()

    def fail_task(self, task_id, error):

        task = self.board.tasks[task_id]

        task.retry_count += 1
        task.error = error

        if task.retry_count <= task.max_retries:
            task.status = TaskStatus.pending
        else:
            task.status = TaskStatus.failed

        self._event("task_failed", task_id)

        self._save()

    def get_ready_tasks(self):

        ready = []

        for task in self.board.tasks.values():

            if task.status != TaskStatus.pending:
                continue

            if all(
                    self.board.tasks[p].status == TaskStatus.finished
                    for p in task.parents
            ):
                ready.append(task)

        return ready

    def get_task_status(self, task_id: str) -> dict:
        """获取任务状态详情"""
        if task_id not in self.board.tasks:
            raise ValueError(f"task {task_id} not found")
        
        task = self.board.tasks[task_id]
        return {
            "task_id": task.task_id,
            "title": task.title,
            "description": task.description,
            "status": task.status.value,
            "worktree": task.worktree,
            "assigned_to": task.assigned_to,
            "parents": task.parents,
            "children": task.children,
            "result": task.result,
            "error": task.error,
            "retry_count": task.retry_count,
            "created_at": task.create_at,
            "started_at": task.started_at,
            "finished_at": task.finished_at,
        }

    def get_all_tasks(self) -> List[dict]:
        """获取所有任务状态"""
        return [
            {
                "task_id": task.task_id,
                "title": task.title,
                "status": task.status.value,
                "assigned_to": task.assigned_to,
                "parents": task.parents,
            }
            for task in self.board.tasks.values()
        ]

    def update_stats(self):

        stats = {
            "pending": 0,
            "running": 0,
            "finished": 0,
            "failed": 0
        }

        for t in self.board.tasks.values():
            stats[t.status.value] += 1

        stats["total"] = len(self.board.tasks)

        self.board.task_stats = stats

    def update_board_status(self):

        tasks = self.board.tasks.values()

        if not tasks:
            self.board.status = TaskBoardStatus.planning.value
            return

        if all(t.status == TaskStatus.finished for t in tasks):
            self.board.status = TaskBoardStatus.finished.value
            return

        if any(t.status == TaskStatus.running for t in tasks):
            self.board.status = TaskBoardStatus.running.value
            return

        ready = self.get_ready_tasks()

        if ready:
            self.board.status = TaskBoardStatus.running.value
            return

        if any(t.status == TaskStatus.failed for t in tasks):
            self.board.status = TaskBoardStatus.failed.value
            return

        self.board.status = TaskBoardStatus.blocked.value

    def bind_worktree(self, worktree: str, task_id: str):

        self.board.tasks[task_id].worktree = worktree
        self._event("task_worktree_bind", task_id)
        if self.board.tasks[task_id].status == TaskStatus.pending:
            self.board.tasks[task_id].status = TaskStatus.running
        self._save()
        return json.dumps(self.board.tasks[task_id].to_dict(), indent=2)

    def unbind_worktree(self, task_id: str):
        task = self.board.tasks[task_id]
        task.worktree = ""
        self._event("task_worktree_unbind", task_id)
        self._save()
        return json.dumps(task.to_dict(), indent=2)

    def _event(self, type, task_id):

        self.board.events.append(
            {
                "type": type,
                "task_id": task_id,
                "time": time.time()
            }
        )

    def _save(self):


        self.update_stats()

        self.update_board_status()

        self.board.update_at = time.time()

        self.store.save(self.board)


    def _load(self):
        self.board = self.store.load()
        logger.info(f"loaded task board with {len(self.board.tasks)} tasks")
        self.update_stats()
        self.update_board_status()
        return self.board


from learn_agents.tools import WORKDIR

_store = TaskBoardStore(WORKDIR.joinpath("tasks.json"))
_task_manager = TaskManager(TaskBoard(), _store)
_task_manager._load()

task_manager = _task_manager


# ============================================================================
# 工具函数封装 (供 Agent 调用)
# ============================================================================

def run_scheduler_task(task_id: str, assigned_to: str) -> str:
    """
    为任务分配执行者 (Agent)
    
    Args:
        task_id: 任务ID
        assigned_to: 分配给的 agent 名称
    
    Returns:
        JSON 结果
    """
    try:
        task_manager.scheduler_task(task_id, assigned_to)
        return json.dumps({
            "status": "ok",
            "message": f"Task {task_id} assigned to {assigned_to}",
            "task_id": task_id,
            "assigned_to": assigned_to,
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[TaskManager] scheduler_task error: {e}")
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


def run_start_task(task_id: str) -> str:
    """
    标记任务开始执行
    
    Args:
        task_id: 任务ID
    
    Returns:
        JSON 结果
    """
    try:
        task_manager.start_task(task_id)
        return json.dumps({
            "status": "ok",
            "message": f"Task {task_id} started",
            "task_id": task_id,
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[TaskManager] start_task error: {e}")
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


def run_finish_task(task_id: str, result: str) -> str:
    """
    标记任务完成
    
    Args:
        task_id: 任务ID
        result: 执行结果
    
    Returns:
        JSON 结果
    """
    try:
        task_manager.finish_task(task_id, result)
        return json.dumps({
            "status": "ok",
            "message": f"Task {task_id} finished",
            "task_id": task_id,
            "result": result[:200] + "..." if len(result) > 200 else result,
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[TaskManager] finish_task error: {e}")
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


def run_fail_task(task_id: str, error: str) -> str:
    """
    标记任务失败
    
    Args:
        task_id: 任务ID
        error: 错误信息
    
    Returns:
        JSON 结果
    """
    try:
        task_manager.fail_task(task_id, error)
        task = task_manager.board.tasks.get(task_id)
        new_status = task.status.value if task else "unknown"
        return json.dumps({
            "status": "ok",
            "message": f"Task {task_id} marked as failed",
            "task_id": task_id,
            "new_status": new_status,
            "error": error,
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[TaskManager] fail_task error: {e}")
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


def run_get_ready_tasks() -> str:
    """
    获取当前就绪的任务列表
    
    Returns:
        JSON 任务列表
    """
    try:
        ready_tasks = task_manager.get_ready_tasks()
        result = [
            {
                "task_id": task.task_id,
                "title": task.title,
                "description": task.description,
                "parents": task.parents,
                "children": task.children,
            }
            for task in ready_tasks
        ]
        return json.dumps({
            "status": "ok",
            "count": len(result),
            "tasks": result,
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[TaskManager] get_ready_tasks error: {e}")
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


def run_get_task_status(task_id: str) -> str:
    """
    获取指定任务的状态详情
    
    Args:
        task_id: 任务ID
    
    Returns:
        JSON 任务状态
    """
    try:
        status = task_manager.get_task_status(task_id)
        return json.dumps({
            "status": "ok",
            "task": status,
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[TaskManager] get_task_status error: {e}")
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)


def run_get_all_tasks() -> str:
    """
    获取所有任务状态
    
    Returns:
        JSON 所有任务列表
    """
    try:
        tasks = task_manager.get_all_tasks()
        task_manager.update_stats()
        stats = task_manager.board.task_stats
        return json.dumps({
            "status": "ok",
            "total": stats.get("total", 0),
            "stats": stats,
            "tasks": tasks,
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"[TaskManager] get_all_tasks error: {e}")
        return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)
