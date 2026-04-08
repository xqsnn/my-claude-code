import json
from typing import Optional

from learn_agents.config import ANTHROPIC_CLIENT, MODEL_NAME
from pathlib import Path
from threading import Thread

from learn_agents import logger

import time

POLL_INTERVAL = 5
IDLE_TIMEOUT = 60



class TeamManager:
    def __init__(self, team_dir: Path):
        self.dir = team_dir
        self.dir.mkdir(exist_ok=True)
        self.config_path = self.dir / "config.json"
        self.config = self._load_config()
        self.threads = {}

    def _load_config(self) -> dict:
        if self.config_path.exists():
            return json.loads(self.config_path.read_text())
        return {"team_name": "default", "members": []}

    def _save_config(self):
        self.config_path.write_text(json.dumps(self.config, indent=2))
        return "save config success"

    def _find_member(self, name: str) -> dict:
        for m in self.config["members"]:
            if m["name"] == name:
                return m
        return None

    def _set_status(self, name: str, status: str):
        member = self._find_member(name)
        if member:
            member["status"] = status
            self._save_config()

    def get_team_name(self):
        get_team_manager()
        return self.config["team_name"]

    def get_teammate_names(self):
        return [teammate["name"] for teammate in self.config["members"]]

    def list_teammates(self):
        if not self.config["members"]:
            return f"No members found"
        team_name = self.config["team_name"]
        teammates = self.config["members"]
        res = f"team_name: {team_name}\n"
        for teammate in teammates:
            res += f"{teammate['name']}, {teammate['role']}, {teammate['status']}\n"
        return res


    def spawn_existing(self, name: str, prompt: str):
        """
        启动已存在的队友 agent。
        
        Args:
            name: 队友名称（必须已存在于配置中）
            prompt: 新的任务提示（会替换原来的 prompt）
        
        Returns:
            str: 操作结果
        """
        member = self._find_member(name)
        
        if not member:
            logger.warning(f"Member {name} not found, use spawn_new to create first")
            return f"Error: '{name}' not found, use spawn_new to create first"
        
        if member["status"] == "working":
            logger.warning(f"Member {name} is already working, skip spawning")
            return f"Warning: '{name}' is already running"
        
        # 如果是 idle/shutdown，可以重新激活
        member["status"] = "working"
        role = member.get("role", "worker")
        
        # 保存配置
        try:
            self._save_config()
        except Exception as e:
            member["status"] = "idle"
            logger.error(f"Failed to save config: {e}")
            return f"Error: failed to save config - {e}"
        
        # 清理旧线程引用（如果存在且已结束）
        if name in self.threads and not self.threads[name].is_alive():
            del self.threads[name]
        
        # 启动新线程
        try:
            thread = Thread(
                target=self._team_loop,
                args=(name, role, prompt),
                daemon=True,
                name=f"TeamLoop-{name}"
            )
            self.threads[name] = thread
            thread.start()
            logger.info(f"Member {name} spawned (existing)")
            return f"{name} spawned"
        except Exception as e:
            member["status"] = "idle"
            self._save_config()
            logger.error(f"Failed to start thread for {name}: {e}")
            return f"Error: failed to spawn - {e}"

    def spawn_new(self, name: str, role: str, prompt: str):
        """
        创建并启动一个新的队友 agent。
        
        Args:
            name: 新队友名称（不能与现有队友重名）
            role: 角色描述
            prompt: 任务提示
        
        Returns:
            str: 操作结果
        """
        member = self._find_member(name)
        
        if member:
            logger.warning(f"Member {name} already exists, use spawn_existing to restart")
            return f"Warning: '{name}' already exists, use spawn_existing to restart"
        
        # 创建新成员
        member = {"name": name, "role": role, "status": "working"}
        self.config["members"].append(member)
        
        # 保存配置
        try:
            self._save_config()
        except Exception as e:
            self.config["members"].remove(member)
            logger.error(f"Failed to save config: {e}")
            return f"Error: failed to save config - {e}"
        
        # 清理旧线程引用（如果存在且已结束）
        if name in self.threads and not self.threads[name].is_alive():
            del self.threads[name]
        
        # 启动新线程
        try:
            thread = Thread(
                target=self._team_loop,
                args=(name, role, prompt),
                daemon=True,
                name=f"TeamLoop-{name}"
            )
            self.threads[name] = thread
            thread.start()
            logger.info(f"Member {name} spawned with role '{role}'")
            return f"{name} spawned"
        except Exception as e:
            member["status"] = "idle"
            self._save_config()
            logger.error(f"Failed to start thread for {name}: {e}")
            return f"Error: failed to spawn - {e}"


    def _team_loop(self, name: str, role: str, prompt: str):
        from learn_agents.team.message_bus import message_bus
        from learn_agents.tasks.task_manager import task_manager

        sys_prompt = (f"You are {name}, role: {role},  "
                      f"use send_message communicate with leader, read the <inbox> complete your task. "
                      f"If there is no task, you can use idle to be idle status.")

        messages = [{"role": "user", "content": prompt}]

        tools, tool_handlers = self._team_tools()
        self._set_status(name, "working")
        try:
            while True:
                # working 状态
                should_shutdown = False
                should_idle = False
                for _ in range(50):
                    my_inbox = message_bus.read_inbox(name)
                    if my_inbox:
                        messages.append({"role": "assistant", "content": f"<inbox>{json.dumps(my_inbox, indent=2)}</inbox>"})
                        messages.append({"role": "user", "content": "Attention your inbox messages"})

                    # agent 自己选择 shutdown
                    if should_shutdown:
                        break
                    # agent 自己选择 idle
                    if should_idle:
                        break

                    print(f"[{name}] ", end="", flush=True)
                    with ANTHROPIC_CLIENT.messages.stream(
                            model=MODEL_NAME,
                            system=sys_prompt,
                            messages=messages,
                            tools=tools,
                            max_tokens=8000,
                    ) as stream:
                        for text in stream.text_stream:
                            print(text, end="", flush=True)
                        print()
                        response = stream.get_final_message()

                    messages.append({"role": "assistant", "content": response.content})
                    if response.stop_reason != "tool_use":
                        break

                    # 执行工具调用
                    tool_results = []

                    for block in response.content:
                        if block.type != "tool_use":
                            continue
                        logger.info(f"tool_use: {block.name} | input: {block.input}")
                        handler = tool_handlers.get(block.name)
                        try:
                            output = handler(**block.input) if handler else f"unknown tool: {block.name}"
                        except Exception as e:
                            output = f"Error: {e}"

                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": str(output),
                        })
                        if block.name == "shutdown_response" and block.input.get("approve"):
                            should_shutdown = True
                        if block.name == "idle":
                            should_idle = True

                    messages.append({
                        "role": "user",
                        "content": tool_results,
                    })
                if should_shutdown:
                    self._set_status(name, "shutdown")
                    break

                # 空闲状态自己找活干
                resume = False
                self._set_status(name, "idle")
                pools = IDLE_TIMEOUT // max(POLL_INTERVAL, 1)
                for _ in range(pools):
                    time.sleep(POLL_INTERVAL)
                    # 1. 看 inbox
                    my_inbox = message_bus.read_inbox(name)
                    if my_inbox:
                        messages.append(
                            {"role": "assistant", "content": f"<inbox>{json.dumps(my_inbox, indent=2)}</inbox>"})
                        messages.append({"role": "user", "content": "Attention your inbox messages"})
                        resume = True
                        break

                    # 2. 看 task_board
                    ready_tasks = task_manager.get_ready_tasks()
                    if len(ready_tasks) > 0:
                        task = ready_tasks[0]
                        task_manager.scheduler_task(task_id=task.task_id, assigned_to=name)
                        message_bus.send_message(sender=name, receiver=name,
                                                 content=f"complete the task: {task.task_id} in task_board",
                                                 msg_type="auto-claimed")
                        resume = True
                        break


                if resume:
                    self._set_status(name, "working")
                else:
                    self._set_status(name, "idle")

                # 重新注入 Meta-prompt
                if len(messages) < 3:
                    reinject_content = reinject(name, role, prompt)
                    messages.insert(0, reinject_content)
        except Exception as e:
            self._set_status(name, "idle")
            logger.error(f"error in team loop, name: * {name} *, exception:  {e}")
            return
        finally:
            pass


    def _team_tools(self):
        from learn_agents.registry import filter_tools
        tools, tool_handlers = filter_tools(excluded=[
            "create_task_board", "create_task", "scheduler_task", "spawn_existing_teammate", "create_and_spawn_teammate"
            "broadcast", "shutdown_request", "check_shutdown_status", "get_ready_tasks", "get_all_tasks", "plan_response"
        ])

        return tools, tool_handlers



TEAM_MANAGER = None

def get_team_manager():
    global TEAM_MANAGER
    if not TEAM_MANAGER:
        TEAM_MANAGER = TeamManager(Path(__file__).parent)
    return TEAM_MANAGER

def run_list_teammates():
    team_manager = get_team_manager()
    return team_manager.list_teammates()

def run_get_teammate_names():
    team_manager = get_team_manager()
    return team_manager.get_teammate_names()

def run_spawn_existing(name: str, prompt: str):
    """启动已存在的队友"""
    team_manager = get_team_manager()
    return team_manager.spawn_existing(name, prompt)


def run_spawn_new(name: str, role: str, prompt: str):
    """创建并启动新队友"""
    team_manager = get_team_manager()
    return team_manager.spawn_new(name, role, prompt)


def reinject(name: str, role: str, team_name: str) -> dict:
    return {
        "role": "user",
        "content": f"<identity>You are '{name}', role: {role}, team: {team_name}. Continue your work.</identity>",
    }