#!/usr/bin/env python3
"""LLM proxy for GenSci v3.

Forwards chat requests to OpenAI-compatible APIs (DeepSeek, OpenAI, etc.)
with tool/function calling support. Handles the full tool-calling loop:
  1. Send user message + tool definitions to LLM
  2. If LLM calls a tool → execute skill on the .h5ad data
  3. Send tool result back to LLM
  4. Return final response (sync or streaming)
"""

from __future__ import annotations

import json
import traceback
from typing import Any

from skills import get_skill, get_openai_tools


DEFAULT_BASE_URL = 'https://api.deepseek.com'
DEFAULT_MODEL = 'deepseek-chat'
DEFAULT_TEMPERATURE = 0.7
MAX_TOOL_ITERATIONS = 5


def _call_llm_sync(
    base_url: str,
    model: str,
    api_key: str,
    messages: list[dict],
    tools: list[dict] | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
) -> dict:
    """Synchronous call to an OpenAI-compatible chat API."""
    from urllib.request import Request, urlopen
    from urllib.error import URLError

    url = f"{base_url.rstrip('/')}/chat/completions"
    body = {
        'model': model,
        'messages': messages,
        'temperature': temperature,
    }
    if tools:
        body['tools'] = tools
        body['tool_choice'] = 'auto'

    req = Request(
        url,
        data=json.dumps(body).encode(),
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        },
        method='POST',
    )
    try:
        with urlopen(req, timeout=120) as resp:
            return json.loads(resp.read())
    except URLError as e:
        error_body = e.read().decode() if hasattr(e, 'read') else str(e)
        return {'error': f'LLM API error: {error_body}'}
    except Exception as e:
        return {'error': f'Request failed: {str(e)}'}


def _extract_tool_calls(response: dict) -> list[dict]:
    """Extract tool calls from an LLM response."""
    choices = response.get('choices', [])
    if not choices:
        return []
    msg = choices[0].get('message', {})
    return msg.get('tool_calls', []) or []


def _execute_tool(tool_call: dict, real_path: str) -> dict:
    """Execute a tool call using the skill registry."""
    func_info = tool_call.get('function', {})
    name = func_info.get('name', '')
    try:
        args = json.loads(func_info.get('arguments', '{}'))
    except json.JSONDecodeError:
        args = {}

    skill = get_skill(name)
    if not skill:
        return {'name': name, 'error': f'Unknown skill: {name}', 'result': None}

    # Always use the request's real_path — never trust LLM-hallucinated paths
    if 'real_path' in {p.name for p in skill.params}:
        args['real_path'] = real_path

    try:
        result = skill.func(**args)
        return {'name': name, 'args': args, 'result': result, 'error': None}
    except Exception as e:
        traceback.print_exc()
        return {'name': name, 'args': args, 'result': None, 'error': str(e)}


def _inject_system_prompt(messages: list[dict]) -> list[dict]:
    """Ensure messages start with a system prompt."""
    system_prompt = (
        "You are a single-cell data analysis assistant connected to a live AnnData dataset. "
        "TOOLS are available — call the appropriate tool IMMEDIATELY when the user asks a "
        "data question. Do NOT ask for the file path (it is automatically provided). "
        "Do NOT suggest writing Python code — use the registered tools.\n\n"
        "Available tools: get_data_summary, search_genes, get_gene_expression, "
        "find_marker_genes, differential_expression, find_related_genes, "
        "plus 16 more (trajectory, perturbation, enrichment, annotation, etc.).\n\n"
        "Call the tool, then explain the numeric results in plain language. "
        "Speak Chinese or English as preferred."
    )
    msgs = list(messages)
    if not msgs or msgs[0].get('role') != 'system':
        msgs.insert(0, {'role': 'system', 'content': system_prompt})
    return msgs


def process_chat(
    messages: list[dict],
    real_path: str,
    api_key: str,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
    temperature: float = DEFAULT_TEMPERATURE,
) -> dict:
    """Process a chat request with tool calling (synchronous).

    Returns final LLM response + tool results.
    """
    tools = get_openai_tools()
    all_tool_results = []
    working_messages = _inject_system_prompt(messages)

    for iteration in range(MAX_TOOL_ITERATIONS):
        response = _call_llm_sync(base_url, model, api_key, working_messages, tools, temperature)

        if 'error' in response:
            return {'error': response['error'], 'tool_results': all_tool_results}

        choices = response.get('choices', [])
        if not choices:
            continue

        choice = choices[0]
        msg = choice.get('message', {})
        content = msg.get('content', '')
        tool_calls = msg.get('tool_calls', [])

        assistant_msg = {'role': 'assistant', 'content': content}
        if tool_calls:
            assistant_msg['tool_calls'] = [
                {
                    'id': tc.get('id', f'call_{i}'),
                    'type': 'function',
                    'function': {
                        'name': tc['function']['name'],
                        'arguments': tc['function']['arguments'],
                    },
                }
                for i, tc in enumerate(tool_calls)
            ]
        working_messages.append(assistant_msg)

        if not tool_calls:
            return {
                'content': content or '',
                'tool_results': all_tool_results,
                'iterations': iteration + 1,
            }

        for tc in tool_calls:
            tool_result = _execute_tool(tc, real_path)
            all_tool_results.append(tool_result)
            tool_call_id = tc.get('id', f'call_{len(all_tool_results)-1}')
            result_content = json.dumps(tool_result.get('result', {}), ensure_ascii=False, default=str)
            if tool_result.get('error'):
                result_content = f'Error: {tool_result["error"]}'
            working_messages.append({
                'role': 'tool',
                'tool_call_id': tool_call_id,
                'content': result_content[:50000],
            })

    return {
        'content': 'Analysis reached maximum iteration limit. Try a more specific question.',
        'tool_results': all_tool_results,
        'iterations': MAX_TOOL_ITERATIONS,
    }


def process_chat_streaming(
    messages: list[dict],
    real_path: str,
    api_key: str,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
    temperature: float = DEFAULT_TEMPERATURE,
):
    """Generator that yields SSE events for streaming chat with tool calling."""
    import urllib.request

    tools = get_openai_tools()
    working_messages = _inject_system_prompt(messages)

    for iteration in range(MAX_TOOL_ITERATIONS):
        url = f"{base_url.rstrip('/')}/chat/completions"
        body = {
            'model': model,
            'messages': working_messages,
            'temperature': temperature,
            'stream': True,
        }
        if tools:
            body['tools'] = tools
            body['tool_choice'] = 'auto'

        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {api_key}',
            },
            method='POST',
        )

        collected_content = ''
        collected_tool_calls: dict[int, dict] = {}

        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                buffer = ''
                while True:
                    chunk = resp.read(1).decode()
                    if not chunk:
                        break
                    buffer += chunk
                    if buffer.endswith('\n\n'):
                        for line in buffer.strip().split('\n'):
                            if not line.startswith('data: '):
                                continue
                            data_str = line[6:]
                            if data_str.strip() == '[DONE]':
                                break
                            try:
                                data = json.loads(data_str)
                            except json.JSONDecodeError:
                                continue
                            delta = data.get('choices', [{}])[0].get('delta', {})
                            if delta.get('content'):
                                collected_content += delta['content']
                                yield {'event': 'message', 'data': json.dumps({'content': delta['content']})}
                            if delta.get('tool_calls'):
                                for tc_delta in delta['tool_calls']:
                                    idx = tc_delta.get('index', 0)
                                    if idx not in collected_tool_calls:
                                        collected_tool_calls[idx] = {
                                            'id': tc_delta.get('id', ''),
                                            'function': {'name': '', 'arguments': ''},
                                        }
                                    tc_entry = collected_tool_calls[idx]
                                    if tc_delta.get('id'):
                                        tc_entry['id'] = tc_delta['id']
                                    if tc_delta.get('function', {}).get('name'):
                                        tc_entry['function']['name'] += tc_delta['function']['name']
                                    if tc_delta.get('function', {}).get('arguments'):
                                        tc_entry['function']['arguments'] += tc_delta['function']['arguments']
                        buffer = ''
        except urllib.error.URLError as e:
            error_body = e.read().decode() if hasattr(e, 'read') else str(e)
            yield {'event': 'error', 'data': json.dumps({'error': f'LLM API error: {error_body}'})}
            return
        except Exception as e:
            yield {'event': 'error', 'data': json.dumps({'error': f'Request failed: {str(e)}'})}
            return

        yield {'event': 'turn_complete', 'data': json.dumps({'content': collected_content})}

        tool_calls_list = list(collected_tool_calls.values())
        if not tool_calls_list:
            yield {'event': 'done', 'data': json.dumps({'final': True})}
            return

        assistant_msg = {'role': 'assistant', 'content': collected_content}
        assistant_msg['tool_calls'] = [
            {
                'id': tc.get('id', f'call_{i}'),
                'type': 'function',
                'function': {
                    'name': tc['function'].get('name', ''),
                    'arguments': tc['function'].get('arguments', '{}'),
                },
            }
            for i, tc in enumerate(tool_calls_list)
        ]
        working_messages.append(assistant_msg)

        for i, tc in enumerate(tool_calls_list):
            func_name = tc.get('function', {}).get('name', '')
            yield {'event': 'tool_call', 'data': json.dumps({'name': func_name, 'args': tc.get('function', {}).get('arguments', '{}')})}
            tool_call_for_exec = {
                'id': tc.get('id', f'call_{i}'),
                'type': 'function',
                'function': {
                    'name': func_name,
                    'arguments': tc.get('function', {}).get('arguments', '{}'),
                },
            }
            tool_result = _execute_tool(tool_call_for_exec, real_path)
            yield {'event': 'tool_result', 'data': json.dumps({
                'name': func_name,
                'result': tool_result.get('result', {}),
                'error': tool_result.get('error'),
            }, default=str, ensure_ascii=False)}
            tool_call_id = tc.get('id', f'call_{i}')
            result_content = json.dumps(tool_result.get('result', {}), ensure_ascii=False, default=str)
            if tool_result.get('error'):
                result_content = f'Error: {tool_result["error"]}'
            working_messages.append({
                'role': 'tool',
                'tool_call_id': tool_call_id,
                'content': result_content[:50000],
            })

        collected_content = ''
        collected_tool_calls = {}

    yield {'event': 'done', 'data': json.dumps({'final': True, 'warning': 'Max iterations reached'})}
