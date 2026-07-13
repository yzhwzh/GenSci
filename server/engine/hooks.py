"""Hooks system — PreToolUse, PostToolUse, Stop hooks."""
from __future__ import annotations
from typing import Any, Callable

_pre_tool_hooks: list[Callable] = []
_post_tool_hooks: list[Callable] = []
_session_stop_hooks: list[Callable] = []

def register_pre_tool(fn: Callable):
    _pre_tool_hooks.append(fn); return fn

def register_post_tool(fn: Callable):
    _post_tool_hooks.append(fn); return fn

def register_session_stop(fn: Callable):
    _session_stop_hooks.append(fn); return fn

def run_pre_tool(name: str, args: dict) -> str | None:
    for hook in _pre_tool_hooks:
        r = hook(name, args)
        if r: return r
    return None

def run_post_tool(name: str, args: dict, result: dict) -> str | None:
    msgs = []
    for hook in _post_tool_hooks:
        m = hook(name, args, result)
        if m: msgs.append(m)
    return '\n'.join(msgs) if msgs else None

def run_session_stop():
    for hook in _session_stop_hooks: hook()
