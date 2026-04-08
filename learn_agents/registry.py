"""
learn_agents.registry
======================
工具注册中心 —— 统一组装 TOOL_HANDLERS 和 Tools。

职责：
  - 从 tools/       导入纯文件系统工具的执行函数
  - 从 capabilities/ 导入各能力模块的执行函数与单例
  - 组装并对外暴露：
      Tools         : 工具 schema 列表（供 Anthropic API 使用）
      TOOL_HANDLERS : 工具名 → 调用函数的映射表

层级关系：
  tools/        → 纯工具实现（文件 / shell）
  capabilities/ → Agent 能力实现（background / compact / skills / task / todo）
  registry.py   → 统一注册与组装（本文件，唯一的拼装点）
  toolsets.py   → 命名 ToolSet 封装（minimal/worker/full），供声明式装配
  config/       → 从 registry 导入后，追加 subagent 工具扩展为 Parent_Tools
"""

# ---------------------------------------------------------------------------
# 纯文件系统工具
# ---------------------------------------------------------------------------
from learn_agents.tools.bash_tools import run_bash
from learn_agents.tools.edit_file import run_edit_file
from learn_agents.tools.read_file import run_read_file
from learn_agents.tools.remove_file import run_remove_file
from learn_agents.tools.write_file import run_write_file

# ---------------------------------------------------------------------------
# Agent 能力模块
# ---------------------------------------------------------------------------
from learn_agents.capabilities.todo import run_todo_tool
from learn_agents.capabilities.skills import run_get_skills_content
from learn_agents.capabilities.background import background_manager
from learn_agents.tasks.task_manager import task_manager
from learn_agents.tools.python_execute import python_execute_tool
from learn_agents.capabilities.load_skill import (
    run_list_available_skills,
)
from learn_agents.tasks.task_manager import (
    run_scheduler_task,
    run_start_task,
    run_finish_task,
    run_fail_task,
    run_get_ready_tasks,
    run_get_task_status,
    run_get_all_tasks,
)

from learn_agents.team.team_manager import run_spawn_existing, run_spawn_new, run_list_teammates, run_get_teammate_names
from learn_agents.team.message_bus import message_bus
from learn_agents.team.shutdown_comm import shutdown_comm
from learn_agents.team.plan_comm import plan_comm
from learn_agents.subagent import run_subagent
from learn_agents.worktree.worktree_manager import worktree_manager

# ---------------------------------------------------------------------------
# TOOL_HANDLERS：工具名 → 可调用对象
# ---------------------------------------------------------------------------
TOOL_HANDLERS = {
    "python_execute_tool": lambda **kw: python_execute_tool(kw.get("code")),
    "bash":            lambda **kw: run_bash(kw.get("command")),
    "edit_file":       lambda **kw: run_edit_file(kw.get("path"), kw.get("old_text"), kw.get("new_text")),
    "read_file":       lambda **kw: run_read_file(kw.get("path"), kw.get("limit")),
    "remove_file":     lambda **kw: run_remove_file(kw.get("path")),
    "write_file":      lambda **kw: run_write_file(kw.get("path"), kw.get("content")),
    "todo": lambda **kw : run_todo_tool(kw.get("items")),
    "load_skills":     lambda **kw: run_get_skills_content(kw.get("name")),
    "background_run":  lambda **kw: background_manager.run(kw.get("command")),
    "background_check": lambda **kw: background_manager.check(kw.get("task_id", "")),
    "create_task_board": lambda **kw: task_manager.create_task_board(kw.get("goal")),
    "create_task": lambda **kw: task_manager.create_task(kw.get("task_id"), kw.get("title"), kw.get("description"), kw.get("parents", [])),
    "list_available_skills": lambda **kw: run_list_available_skills(),
    "scheduler_task": lambda **kw: run_scheduler_task(kw.get("task_id"), kw.get("assigned_to")),
    "start_task": lambda **kw: run_start_task(kw.get("task_id")),
    "finish_task": lambda **kw: run_finish_task(kw.get("task_id"), kw.get("result")),
    "fail_task": lambda **kw: run_fail_task(kw.get("task_id"), kw.get("error")),
    "get_ready_tasks": lambda **kw: run_get_ready_tasks(),
    "get_task_status": lambda **kw: run_get_task_status(kw.get("task_id")),
    "get_all_tasks": lambda **kw: run_get_all_tasks(),
    "list_teammates": lambda **kw: run_list_teammates(),
    "send_message": lambda **kw: message_bus.send_message(kw.get("sender"), kw.get("receiver"), kw.get("content")),
    "read_inbox": lambda **kw: message_bus.read_inbox(kw.get("name")),
    "broadcast": lambda **kw: message_bus.broadcast(kw.get("sender"), kw.get("content"), run_get_teammate_names()),
    "spawn_existing_teammate": lambda **kw: run_spawn_existing(kw.get("name"), kw.get("prompt")),
    "create_and_spawn_teammate": lambda **kw: run_spawn_new(kw.get("name"), kw.get("role"), kw.get("prompt")),
    "run_subagent": lambda **kw: run_subagent(kw.get("prompt")),
    "shutdown_request": lambda **kw: shutdown_comm.shutdown_request(kw.get("sender"), kw.get("receiver")),
    "check_shutdown_status": lambda **kw: shutdown_comm.check_shutdown_status(kw.get("receiver"), kw.get("request_id")),
    "shutdown_response": lambda **kw: shutdown_comm.shutdown_response(kw.get("sender"), kw.get("receiver"), kw.get("approve"), kw.get("request_id")),
    "plan_request": lambda **kw: plan_comm.plan_request(kw.get("sender"), kw.get("receiver"), kw.get("content")),
    "check_plan_status": lambda **kw: plan_comm.check_plan_status(kw.get("receiver"), kw.get("request_id")),
    "plan_response": lambda **kw: plan_comm.plan_response(kw.get("sender"), kw.get("receiver"), kw.get("approve"), kw.get("request_id")),
    "idle": lambda **kw: "Lead does not idle.",
    "create_worktree": lambda **kw: worktree_manager.worktree_create(kw.get("name"), kw.get("task_id"), kw.get("base_ref", "HEAD")),
}

# ---------------------------------------------------------------------------
# Tools：工具 schema 列表（供 Anthropic API 注册）
# ---------------------------------------------------------------------------
Tools = [
    {
        "name": "python_execute_tool",
        "description": "Execute Python code in a sandbox environment",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Python code to execute"
                }
            },
            "required": ["code"]
        }
    },
    {
        "name": "bash",
        "description": "Run a shell command.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string"}
            },
            "required": ["command"],
        },
    },
    {
        "name": "edit_file",
        "description": "Edit the content of a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "old_text": {"type": "string"},
                "new_text": {"type": "string"}
            },
            "required": ["path", "old_text", "new_text"],
        },
    },
    {
        "name": "read_file",
        "description": "Read the content of a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "limit": {"type": "integer"}
            },
            "required": ["path", "limit"],
        },
    },
    {
        "name": "remove_file",
        "description": "Remove a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"}
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"}
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "todo_tool",
        "description": "Update task list. Track progress on multi-step tasks.",
        "input_schema": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "properties": {
                        "id": {"type": "string"},
                        "text": {"type": "string"},
                        "status": {
                            "type": "string",
                            "enum": ["pending", "in_progress", "completed"]
                        }
                    },
                    "required": ["id", "text", "status"],
                },
            },
            "required": ["items"],
        },
    },
    {
        "name": "load_skills",
        "description": "根据skills的name获取其详细信息",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "background_run",
        "description": "在后台异步运行命令行，会立即返回task_id",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string"
                }
            },
            "required": ["command"],
        }
    },
    {
        "name": "background_check",
        "description": "检查后台异步任务状态，不传task_id则检查全部",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "string"
                }
            },
            "required": [],
        }
    },
    {
        "name": "create_task",
        "description": "在task_board中创建一个任务",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "title": {"type": "string"},
                "description": {"type": "string"},
                "parents": {
                    "type": "array",
                    "items": {
                        "task_id": {"type": "string"}
                    }
                },
            },
            "required": ["task_id", "title", "description"],
        }
    },
    {
        "name": "create_task_board",
        "description": "为当前目标创建一个整合的task_board",
        "input_schema": {
            "type": "object",
            "properties": {
                "goal": {"type": "string"},
            },
            "required": ["goal"],
        }
    },
    {
        "name": "list_available_skills",
        "description": "列出当前所有可用的 skills 及其描述。在决定创建什么 Agent 之前，应先调用此工具了解有哪些能力可用。",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "scheduler_task",
        "description": "为任务分配执行者 (Agent)",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "任务ID"},
                "assigned_to": {"type": "string", "description": "分配给的 agent 名称"},
            },
            "required": ["task_id", "assigned_to"],
        },
    },
    {
        "name": "start_task",
        "description": "标记任务开始执行",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "任务ID"},
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "finish_task",
        "description": "标记任务完成",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "任务ID"},
                "result": {"type": "string", "description": "执行结果"},
            },
            "required": ["task_id", "result"],
        },
    },
    {
        "name": "fail_task",
        "description": "标记任务失败",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "任务ID"},
                "error": {"type": "string", "description": "错误信息"},
            },
            "required": ["task_id", "error"],
        },
    },
    {
        "name": "get_ready_tasks",
        "description": "获取当前就绪的任务列表（依赖已完成的父任务）",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "get_task_status",
        "description": "获取指定任务的状态详情",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "description": "任务ID"},
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "get_all_tasks",
        "description": "获取所有任务状态",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "list_teammates",
        "description": "List all teammates and their status.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "send_message",
        "description": "Send a message from a sender to a specific receiver.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sender": {
                    "type": "string",
                    "description": "Name of the sender"
                },
                "receiver": {
                    "type": "string",
                    "description": "Name of the receiver"
                },
                "content": {
                    "type": "string",
                    "description": "Message content"
                }
            },
            "required": ["sender", "receiver", "content"],
        },
    },
    {
        "name": "read_inbox",
        "description": "Read your inbox messages, you can only read your own inbox messages.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Name of the user whose inbox to read"
                }
            },
            "required": ["name"],
        },
    },
    {
        "name": "broadcast",
        "description": "Broadcast a message to all team members.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sender": {
                    "type": "string",
                    "description": "Name of the sender"
                },
                "content": {
                    "type": "string",
                    "description": "Message content to broadcast"
                }
            },
            "required": ["sender", "content"],
        },
    },
    {
        "name": "spawn_existing_teammate",
        "description": "Restart an existing teammate agent with a new prompt. Teammate must already exist in the team.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Name of the existing team member"
                },
                "prompt": {
                    "type": "string",
                    "description": "New task prompt for the teammate"
                }
            },
            "required": ["name", "prompt"],
        },
    },
    {
        "name": "create_and_spawn_teammate",
        "description": "Create a new teammate and spawn it. Fails if teammate with same name already exists.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Name of the new team member (must be unique)"
                },
                "role": {
                    "type": "string",
                    "description": "Role of the new team member"
                },
                "prompt": {
                    "type": "string",
                    "description": "System prompt or instructions for the new member"
                }
            },
            "required": ["name", "role", "prompt"],
        },
    },
    {
        "name": "subagent",
        "description": (
            "开启一个新的子 agent 执行任务。"
            "子 agent 只返回执行结果，不污染主 agent 上下文，不继承历史对话，但共享文件系统。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "prompt": {
                    "type": "string",
                    "description": "给子 agent 的详细任务描述"
                },
                "description": {
                    "type": "string",
                    "description": "任务的简短描述（仅用于日志展示）"
                },
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "shutdown_request",
        "description": "请求关闭指定的队友 (teammate)。会向目标队友发送关闭请求并返回 request_id 用于后续状态检查。",
        "input_schema": {
            "type": "object",
            "properties": {
                "sender": {
                    "type": "string",
                    "description": "发送关闭请求的 sender 名称"
                },
                "receiver": {
                    "type": "string",
                    "description": "接收关闭请求的 receiver 名称"
                }
            },
            "required": ["sender", "receiver"],
        },
    },
    {
        "name": "check_shutdown_status",
        "description": "检查某个队友的关闭请求状态。",
        "input_schema": {
            "type": "object",
            "properties": {
                "receiver": {
                    "type": "string",
                    "description": "接收关闭请求的 receiver 名称"
                },
                "request_id": {
                    "type": "string",
                    "description": "关闭请求的 request_id"
                }
            },
            "required": ["receiver", "request_id"],
        },
    },
    {
        "name": "shutdown_response",
        "description": "对收到的关闭请求进行响应（批准或拒绝）。",
        "input_schema": {
            "type": "object",
            "properties": {
                "sender": {
                    "type": "string",
                    "description": "响应关闭请求的 sender 名称"
                },
                "receiver": {
                    "type": "string",
                    "description": "接收响应的 receiver 名称"
                },
                "approve": {
                    "type": "boolean",
                    "description": "是否批准关闭请求"
                },
                "request_id": {
                    "type": "string",
                    "description": "关闭请求的 request_id"
                }
            },
            "required": ["sender", "receiver", "approve", "request_id"],
        },
    },
    {
        "name": "plan_request",
        "description": "向 leader 申请批准某个计划。发送后返回 request_id 用于后续状态查询。",
        "input_schema": {
            "type": "object",
            "properties": {
                "sender": {
                    "type": "string",
                    "description": "发送计划请求的 sender 名称"
                },
                "receiver": {
                    "type": "string",
                    "description": "接收计划请求的 receiver 名称"
                },
                "content": {
                    "type": "string",
                    "description": "计划内容"
                }
            },
            "required": ["sender", "receiver", "content"],
        },
    },
    {
        "name": "check_plan_status",
        "description": "查询计划的审核状态。",
        "input_schema": {
            "type": "object",
            "properties": {
                "receiver": {
                    "type": "string",
                    "description": "接收计划请求的 receiver 名称"
                },
                "request_id": {
                    "type": "string",
                    "description": "计划请求的 request_id"
                }
            },
            "required": ["receiver", "request_id"],
        },
    },
    {
        "name": "plan_response",
        "description": "对收到的计划请求进行响应（批准或拒绝）。",
        "input_schema": {
            "type": "object",
            "properties": {
                "sender": {
                    "type": "string",
                    "description": "响应计划请求的 sender 名称"
                },
                "receiver": {
                    "type": "string",
                    "description": "接收响应的 receiver 名称"
                },
                "approve": {
                    "type": "boolean",
                    "description": "是否批准计划请求"
                },
                "request_id": {
                    "type": "string",
                    "description": "计划请求的 request_id"
                }
            },
            "required": ["sender", "receiver", "approve", "request_id"],
        },
    },
    {
        "name": "idle",
        "description": "Enter idle state (for lead -- rarely used).",
        "input_schema": {
            "type": "object", "properties": {}
        }
     },
    {
        "name": "create_worktree",
        "description": "create git worktree for task. Do not create worktree for every tasks",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "worktree name"
                },
                "task_id": {
                    "type": "string",
                    "description": "task id"
                },
                "base_ref": {
                    "type": "string",
                    "description": "the base ref for worktree"
                }
            },
            "required": ["name", "task_id"],
        },
    },
]

__all__ = [
    "Tools",
    "TOOL_HANDLERS",
    "TOOL_REGISTRY",
    "get_tools",
    "get_handlers",
    "filter_tools"
]


# ============================================================================
# 工具注册中心 - 支持按需选取工具
# ============================================================================

def _build_tool_registry():
    """
    构建工具注册表：将 Tools 和 TOOL_HANDLERS 合并为一个字典。
    
    Returns:
        dict: {tool_name: {"schema": tool_schema, "handler": handler_function}}
    """
    registry = {}
    for tool_schema in Tools:
        name = tool_schema["name"]
        handler = TOOL_HANDLERS.get(name)
        registry[name] = {
            "schema": tool_schema,
            "handler": handler,
        }
    return registry


# 工具注册表（懒加载）
TOOL_REGISTRY = None


def _get_tool_registry():
    """懒加载工具注册表"""
    global TOOL_REGISTRY
    if TOOL_REGISTRY is None:
        TOOL_REGISTRY = _build_tool_registry()
    return TOOL_REGISTRY


def get_tools(tool_names: list[str] | str | None = None) -> list[dict]:
    """
    根据工具名称列表获取工具 schema。
    
    Args:
        tool_names: 工具名称列表，或逗号分隔的字符串，或 None（返回全部）
    
    Returns:
        list[dict]: 工具 schema 列表
    """
    registry = _get_tool_registry()
    
    if tool_names is None:
        # 返回全部工具
        return list(registry.values())
    
    # 规范化输入
    if isinstance(tool_names, str):
        tool_names = [n.strip() for n in tool_names.split(",") if n.strip()]
    
    result = []
    for name in tool_names:
        if name in registry:
            result.append(registry[name]["schema"])
        else:
            from learn_agents import logger
            logger.warning(f"[Registry] Tool '{name}' not found in registry")
    
    return result


def get_handlers(tool_names: list[str] | str | None = None) -> dict:
    """
    根据工具名称列表获取工具 handlers。
    
    Args:
        tool_names: 工具名称列表，或逗号分隔的字符串，或 None（返回全部）
    
    Returns:
        dict: {tool_name: handler_function}
    """
    registry = _get_tool_registry()
    
    if tool_names is None:
        # 返回全部 handlers
        return {name: item["handler"] for name, item in registry.items() if item["handler"]}
    
    # 规范化输入
    if isinstance(tool_names, str):
        tool_names = [n.strip() for n in tool_names.split(",") if n.strip()]
    
    result = {}
    for name in tool_names:
        if name in registry and registry[name]["handler"]:
            result[name] = registry[name]["handler"]
        else:
            from learn_agents import logger
            logger.warning(f"[Registry] Handler for '{name}' not found")
    
    return result


def filter_tools(
    allowed: list[str] | str | None = None,
    excluded: list[str] | str | None = None,
) -> tuple[list[dict], dict]:
    """
    按白名单或黑名单过滤工具。
    
    Args:
        allowed: 允许的工具名称列表（白名单），None 表示不限制
        excluded: 排除的工具名称列表（黑名单），None 表示不排除
    
    Returns:
        tuple: (tools, handlers)
            - tools: 工具 schema 列表
            - handlers: 工具 handler 字典
    
    Examples:
        # 只允许 bash 和 read_file
        filter_tools(allowed=["bash", "read_file"])
        
        # 排除 create_agent
        filter_tools(excluded=["create_agent"])
        
        # 允许指定或字符串
        filter_tools(allowed="bash,read_file,write_file")
    """
    registry = _get_tool_registry()
    
    # 规范化 allowed
    if allowed is not None:
        if isinstance(allowed, str):
            allowed = [n.strip() for n in allowed.split(",") if n.strip()]
    
    # 规范化 excluded
    if excluded is not None:
        if isinstance(excluded, str):
            excluded = [n.strip() for n in excluded.split(",") if n.strip()]
    
    tools = []
    handlers = {}
    
    for name, item in registry.items():
        # 白名单检查
        if allowed is not None and name not in allowed:
            continue
        
        # 黑名单检查
        if excluded is not None and name in excluded:
            continue
        
        tools.append(item["schema"])
        if item["handler"]:
            handlers[name] = item["handler"]
    
    return tools, handlers
