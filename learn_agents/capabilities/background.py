import queue
import subprocess
import threading
import time
from typing import Dict, Optional
from dataclasses import dataclass, field
import uuid

from learn_agents import logger
from learn_agents.tools import WORKDIR


@dataclass
class BackgroundTask:
    status: str
    command: str
    result: str = ""
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None  # 记录完成时间，方便清理


class BackgroundManager:
    def __init__(self, max_history: int = 50, _auto_cleanup_after: int = 3600):
        """
        Args:
            max_history: 保留最近 N 个已完成任务
        """
        self.tasks: Dict[str, BackgroundTask] = {}
        self._notification_queue: list[dict] = []
        self._lock = threading.Lock()
        self._max_history = max_history
        self._auto_cleanup_after = _auto_cleanup_after

    def get_notification_queue(self):
        return self._notification_queue

    def run(self, command: str) -> str:
        task_id = str(uuid.uuid4())[:8]  # 截短更易读

        with self._lock:  # 🔒 保护 tasks 写入
            self.tasks[task_id] = BackgroundTask("running", command)

        thread = threading.Thread(
            target=self._execute,
            args=(task_id, command),
            daemon=True  # 主程序退出时自动结束
        )
        thread.start()

        logger.info(f"[bg:{task_id}] Started: {command[:60]}")
        return f"Background task {task_id} started: {command[:60]}"

    def _execute(self, task_id: str, command: str):
        """后台线程执行"""
        try:
            r = subprocess.run(
                command, shell=True, cwd=WORKDIR,
                capture_output=True, text=True, timeout=300
            )
            # 正确截断：合并后再截
            full_output = (r.stdout or "") + (r.stderr or "")
            result = full_output[:5000]  # 整体截断
            status = "completed"

        except subprocess.TimeoutExpired:
            result = "Error: Timeout (300s)"
            status = "timeout"
        except Exception as e:
            result = f"Error: {str(e)}"
            status = "error"

        # 🔒 保护共享状态修改
        with self._lock:
            if task_id in self.tasks:
                task = self.tasks[task_id]
                task.status = status
                task.result = result
                task.completed_at = time.time()

            # 通知队列
            self._notification_queue.append({
                "task_id": task_id,
                "status": status,
                "command": command[:60],
                "result": result[:200]  # 通知里简短点
            })

            # 🧹 可选：立即清理或标记待清理
            self._cleanup_if_needed()

    def check(self, task_id: Optional[str] = None) -> str:
        """查询任务状态"""
        with self._lock:  # 🔒 保护读取
            if task_id:
                task = self.tasks.get(task_id)
                if not task:
                    return f"Task {task_id} not found."
                return self._format_task(task_id, task)

            # 列出所有
            if not self.tasks:
                return "No background tasks."
            return "\n".join(
                self._format_task(tid, t) for tid, t in self.tasks.items()
            )

    def _format_task(self, tid: str, task: BackgroundTask) -> str:
        """格式化单个任务"""
        preview = task.result[:200].replace("\n", " ")
        return f"[{task.status:12}] {tid}: {task.command[:50]}{'...' if len(task.command) > 50 else ''} | {preview}{'...' if len(task.result) > 200 else ''}"

    def drain_notifications(self) -> list[dict]:
        """获取并清空通知队列"""
        with self._lock:
            notifs = self._notification_queue.copy()
            self._notification_queue.clear()
            return notifs

    # ==================== 清理机制 ====================

    def _cleanup_if_needed(self):
        """内部调用：清理旧任务（需持有锁）"""
        if len(self.tasks) <= self._max_history:
            return

        # 找出可清理的已完成任务（按完成时间排序）
        completed = [
            (tid, t) for tid, t in self.tasks.items()
            if t.status in ("completed", "timeout", "error")
               and t.completed_at
               and (time.time() - t.completed_at > self._auto_cleanup_after)
        ]

        # 按完成时间升序，清理最老的
        completed.sort(key=lambda x: x[1].completed_at)

        to_remove = len(self.tasks) - self._max_history
        for tid, _ in completed[:to_remove]:
            del self.tasks[tid]
            logger.debug(f"[bg:{tid}] Cleaned up")


background_manager = BackgroundManager()