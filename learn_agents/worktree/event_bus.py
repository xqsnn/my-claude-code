from datetime import datetime
import json
from learn_agents import logger
from pathlib import Path

WORK_DIR = Path.cwd()

class EventBus:
    """
    记录 worktree 的轻量日志
    """
    def __init__(self, work_dir: Path):
        bus_file = work_dir.joinpath("bus_file.jsonl")
        if Path.exists(bus_file):
            self.bus_file = bus_file
        else:
            self.bus_file = None

    def submit(self,
               event: str,
               task: dict | None = None,
               worktree:dict | None = None,
               error: str | None = None):
        """
        向 event_bus 提交信息
        """
        now = datetime.now()
        play_road = {
            "event": event,
            "task": task,
            "worktree": worktree,
            "time": f"{now:%Y-%m-%d %H:%M:%S}",
        }
        if error is not None:
            play_road.update({"error": error})
        try:
            with self.bus_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(play_road) + "\n")
        except Exception as e:
            logger.error(f"--event bus submit error, event: {event}\ntask: {task}\nworktree: {worktree}\nerror_msg: {e}")

    def read_recent_messages(self, limit: int=10):
        """
        读一下 bus_file 中的信息
        """
        limit = max(limit, 100)
        bus_file = self.bus_file.read_text(encoding="utf-8")
        lines = bus_file.splitlines()
        lines = lines[-limit:]
        msgs = []
        for line in lines:
            try:
                msgs.append(json.loads(line))
            except Exception as e:
                msgs.append({"event": "parse_error", "message": line})
        return msgs


event_bus = EventBus(WORK_DIR)