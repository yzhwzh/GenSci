"""Unified Tool Interface — 对标 Claude Code 的 Tool 接口。

所有工具（Native + MCP）统一用此接口，LLM function calling 统一输出。
"""
from __future__ import annotations
from typing import Any, Callable


class Tool:
    """Base tool interface — 所有工具的基类。

    Claude Code 对应 src/Tool.ts 中的 Tool 接口。
    """
    def __init__(self, name: str, description: str, input_schema: dict,
                 is_mcp: bool = False, server_name: str = '', mcp_tool_name: str = ''):
        self.name = name
        self.description = description
        self.input_schema = input_schema
        self.is_mcp = is_mcp
        self.server_name = server_name
        self.mcp_tool_name = mcp_tool_name

    def to_openai_tool(self) -> dict | None:
        """转换为 OpenAI function calling schema。子类覆盖。"""
        raise NotImplementedError


class NativeTool(Tool):
    """本地计算工具——直接调用 Python 函数，不走 MCP。

    对标 Claude Code 的 Builtin Tool（BashTool, FileReadTool 等）。
    """
    def __init__(self, name: str, description: str, input_schema: dict,
                 fn: Callable | None = None):
        super().__init__(name=name, description=description, input_schema=input_schema,
                         is_mcp=False)
        self.fn = fn

    def to_openai_tool(self) -> dict | None:
        """转换为 OpenAI function calling schema。

        有 fn → 输出 tool 定义；无 fn（SKILL.md-only）→ 返回 None。
        """
        if self.fn is None:
            return None
        return {
            'type': 'function',
            'function': {
                'name': self.name,
                'description': self.description,
                'parameters': self.input_schema,
            },
        }

    def call(self, **kwargs) -> Any:
        """执行本地函数。"""
        if self.fn is None:
            raise RuntimeError(f'NativeTool {self.name} has no registered function')
        return self.fn(**kwargs)


class MCPToolProxy(Tool):
    """MCP 工具代理——通过 JSON-RPC 调用外部 MCP Server。

    对标 Claude Code 的 MCPTool（mcp__server__tool 命名）。
    命名规则: mcp__{server_name}__{tool_name}
    """
    def __init__(self, name: str, description: str, input_schema: dict,
                 server_name: str, mcp_tool_name: str):
        super().__init__(name=name, description=description, input_schema=input_schema,
                         is_mcp=True, server_name=server_name, mcp_tool_name=mcp_tool_name)

    @property
    def fq_name(self) -> str:
        """Fully qualified MCP tool name: mcp__server__tool"""
        return f'mcp__{self.server_name}__{self.mcp_tool_name}'

    def to_openai_tool(self) -> dict:
        """转换为 OpenAI function calling schema。"""
        return {
            'type': 'function',
            'function': {
                'name': self.fq_name,
                'description': self.description,
                'parameters': self.input_schema,
            },
        }
