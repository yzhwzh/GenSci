"""GenSci Core — 统一工具接口 + MCP 管理器。"""
from .tool import Tool, NativeTool, MCPToolProxy
from .mcp_manager import MCPManager, MCPServerConnection

__all__ = ['Tool', 'NativeTool', 'MCPToolProxy', 'MCPManager', 'MCPServerConnection']
