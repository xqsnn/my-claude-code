import json
import subprocess
from pathlib import Path
from learn_agents import logger
import re
import time

WORKDIR = Path.cwd()

class WorktreeManager:
    def __init__(self):
        self.repo_root = self._get_repo_root(WORKDIR)
        self.namespaces_path = WORKDIR.joinpath("namespace.json")
        if not self.namespaces_path.exists():
            self.namespaces_path.write_text(json.dumps({"worktrees": []}), encoding="utf-8")
        self.task_manager = None
        self.event_bus = None
        self.dir = self.repo_root  / ".worktrees"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _construct_model(self):
        if self.task_manager is None:
            from learn_agents.tasks.task_manager import task_manager
            self.task_manager = task_manager
        if self.event_bus is None:
            from learn_agents.worktree.event_bus import event_bus
            self.event_bus = event_bus

    def _get_repo_root(self, cwd: Path) -> Path | None:
        """
        根据当前工作目录确定当前git仓库
        """
        try:
            r = subprocess.run(
                ['git', 'rev-parse', '--show-toplevel'],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=10
            )
            if r.returncode != 0:
                return None
            repo_root = Path(r.stdout.strip())
            return repo_root if Path.exists(repo_root) else None
        except Exception as e:
            logger.error(f"get repo root error: {e}")
            raise ValueError(f"get repo root error, error msg: {e}")

    def _run_git(self, args: list[str]):
        r = subprocess.run(
            ["git", *args],
            cwd=self.repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10
        )
        if r.returncode != 0:
            stdout = r.stdout or ""
            stderr = r.stderr or ""
            msg = (stdout + stderr).strip()
            raise RuntimeError(msg or f"git {' '.join(args)} failed")
        stdout = r.stdout or ""
        stderr = r.stderr or ""
        return (stdout + stderr).strip() or "(no output)"

    def _load_namespaces(self):
        if not self.namespaces_path.exists():
            return {}

        content = self.namespaces_path.read_text().strip()
        if not content:
            return {}

        return json.loads(content)

    def _save_namespaces(self, namespaces: dict):
        return self.namespaces_path.write_text(json.dumps(namespaces, indent=2))

    def _find(self, name: str):
        namespace_content = self._load_namespaces()
        for wt in namespace_content.get("worktrees", []):
            if wt.get("name") == name:
                return wt
        return None

    def _validate_name(self, name: str):
        if not re.fullmatch(r"[a-zA-Z0-9._-]{1,40}", name):
            raise ValueError("Invalid worktree name. Use 1-40 chars: letters, numbers, ., _, -")
        namespace_content = self._load_namespaces()
        for wt in namespace_content.get("worktrees", []):
            if wt.get("name") == name:
                raise ValueError(f"Worktree '{name}' already exists in index")

    def _validate_task_id(self, task_id: str):
        if not task_id in self.task_manager.board.tasks.keys():
            raise ValueError("Wrong task_id. Not in task board")

    def worktree_create(self, name: str, task_id: str, base_ref: str="HEAD"):
        """
        为当前任务创建 worktree
        """
        self._validate_name(name)
        self._construct_model()
        self._validate_task_id(task_id)

        path = self.dir / name
        branch = f"wt/{name}"

        self.event_bus.submit(
            "worktree.create.before",
            task={"id": task_id} if task_id is not None else {},
            worktree={"name": name, "base_ref": base_ref},
        )
        try:
            self._run_git(["worktree", "add", "-b", branch, str(path), base_ref])
            entry = {
                "name": name,
                "path": str(path),
                "branch": branch,
                "task_id": task_id,
                "status": "active",
                "created_at": time.time(),
            }
            namespace = self._load_namespaces()
            namespace["worktrees"].append(entry)
            self._save_namespaces(namespace)
            if task_id is not None:
                self.task_manager.bind_worktree(worktree=name, task_id=task_id)

            self.event_bus.submit(
                "worktree.create.after",
                task={"id": task_id} if task_id is not None else {},
                worktree={
                    "name": name,
                    "path": str(path),
                    "branch": branch,
                    "status": "active",
                },
            )
            return json.dumps(entry, indent=2)
        except Exception as e:
            self.event_bus.submit(
                "worktree.create.failed",
                task={"id": task_id} if task_id is not None else {},
                worktree={"name": name, "base_ref": base_ref},
                error=str(e),
            )
            raise ValueError(f"worktree.create.failed, error msg: {e}")

    def list_all(self) -> str:
        namespace = self._load_namespaces()
        wts = namespace.get("worktrees", [])
        if not wts:
            return "No worktrees in index."
        lines = []
        for wt in wts:
            suffix = f" task={wt['task_id']}" if wt.get("task_id") else ""
            lines.append(
                f"[{wt.get('status', 'unknown')}] {wt['name']} -> "
                f"{wt['path']} ({wt.get('branch', '-')}){suffix}"
            )
        return "\n".join(lines)

    def status(self, name: str) -> str:
        """
        查询 worktree 状态
        """
        wt = self._find(name)
        if not wt:
            return f"Error: Unknown worktree '{name}'"
        path = Path(wt["path"])
        if not path.exists():
            return f"Error: Worktree path missing: {path}"
        r = subprocess.run(
            ["git", "status", "--short", "--branch"],
            cwd=path,
            capture_output=True,
            text=True,
            timeout=60,
        )
        text = (r.stdout + r.stderr).strip()
        return text or "Clean worktree"

    def worktree_run(self, name: str, command: str) -> str:
        """
        在当前隔离的 worktree 中运行 agent 修改文件
        """
        dangerous = ["rm -rf /", "sudo", "shutdown", "reboot", "> /dev/"]
        if any(d in command for d in dangerous):
            return "Error: Dangerous command blocked"
        wt = self._find(name)
        if not wt:
            return f"Error: Unknown worktree '{name}'"
        path = Path(wt["path"])
        if not path.exists():
            return f"Error: Worktree path missing: {path}"
        try:
            r = subprocess.run(
                command,
                shell=True,
                cwd=path,
                capture_output=True,
                text=True,
                timeout=300,
            )
            out = (r.stdout + r.stderr).strip()
            return out[:50000] if out else "(no output)"
        except subprocess.TimeoutExpired:
            return "Error: Timeout (300s)"

    def worktree_remove(self, name: str, force: bool = False, complete_task: bool = False) -> str:
        """
        当前你任务执行失败， 直接删除这个 worktree
        """
        self._construct_model()
        wt = self._find(name)
        if not wt:
            return f"Error: Unknown worktree '{name}'"

        self.event_bus.submit(
            "worktree.remove.before",
            task={"id": wt.get("task_id")} if wt.get("task_id") is not None else {},
            worktree={"name": name, "path": wt.get("path")},
        )
        try:
            args = ["worktree", "remove"]
            if force:
                args.append("--force")
            args.append(wt["path"])
            self._run_git(args)

            if complete_task and wt.get("task_id") is not None:
                task_id = wt["task_id"]
                task = self.task_manager.board.tasks.get(task_id)
                if task:
                    before = task.to_dict()
                    self.task_manager.finish_task(task_id=task_id, result="")
                    self.task_manager.unbind_worktree(task_id=task_id)
                    self.event_bus.submit(
                        "task.completed",
                        task={
                            "id": task_id,
                            "subject": before.get("subject", ""),
                            "status": "completed",
                        },
                        worktree={"name": name},
                    )
                else:
                    logger.warning(f"Task {task_id} not found when trying to complete task for worktree {name}")

            namespace = self._load_namespaces()
            for item in namespace.get("worktrees", []):
                if item.get("name") == name:
                    item["status"] = "removed"
                    item["removed_at"] = time.time()
            self._save_namespaces(namespace)

            self.event_bus.submit(
                "worktree.remove.after",
                task={"id": wt.get("task_id")} if wt.get("task_id") is not None else {},
                worktree={"name": name, "path": wt.get("path"), "status": "removed"},
            )
            return f"Removed worktree '{name}'"
        except Exception as e:
            self.event_bus.submit(
                "worktree.remove.failed",
                task={"id": wt.get("task_id")} if wt.get("task_id") is not None else {},
                worktree={"name": name, "path": wt.get("path")},
                error=str(e),
            )
            raise ValueError(f"worktree.remove.failed, error msg: {e}")

    def worktree_keep(self, name: str):
        """
        保留当前任务
        """
        self._construct_model()
        wt = self._find(name)
        if not wt:
            return f"Error: Unknown worktree '{name}'"
        namespace = self._load_namespaces()
        kept = None
        for item in namespace.get("worktrees", []):
            if item.get("name") == name:
                item["status"] = "kept"
                item["kept_at"] = time.time()
                kept = item
        self._save_namespaces(namespace)
        self.event_bus.submit(
            "worktree.keep",
            task={"id": wt.get("task_id")} if wt.get("task_id") is not None else {},
            worktree={
                "name": name,
                "path": wt.get("path"),
                "status": "kept",
            },
        )
        return json.dumps(kept, indent=2) if kept else f"Error: Unknown worktree '{name}'"

worktree_manager = WorktreeManager()