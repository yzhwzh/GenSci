#!/usr/bin/env python3
"""LLM Proxy — thin wrapper around the Agent Engine.

Compatibility shim: maintains the same API contract as V3,
but delegates all logic to the agent pipeline.
Supports both OpenAI and Anthropic API formats (auto-detected).
"""
from __future__ import annotations
import json, re as _re
from urllib.request import Request as _Req, urlopen as _urlopen
from urllib.error import URLError as _URLErr
from agent import process_chat as _agent_process_chat

DEFAULT_BASE_URL = 'https://api.deepseek.com'
DEFAULT_MODEL = 'deepseek-chat'
DEFAULT_TEMPERATURE = 0.7
MAX_TOOL_ITERATIONS = 5
MAX_LITERATURE_ITERATIONS = 6

# LITERATURE_SYSTEM_PROMPT removed — agent pipeline handles prompt generation via assemble_prompt()


# ── API format detection & helpers ─────────────────────────────

def _api_url(base_url: str) -> tuple[str, str]:
    if 'anthropic' in base_url.lower():
        return (base_url.rstrip('/'), 'anthropic')
    return (base_url.rstrip('/'), 'openai')


def _build_anthropic_request(messages, tools, model, api_key, base_url, temperature, stream=True):
    """Build Anthropic-format request. Returns (url, body, headers).

    Anthropic requires:
    - Messages: user, assistant (with tool_use), user (with tool_results), assistant...
    - All tool_results must be in a SINGLE user message following the assistant.
    """
    system_parts = []
    anth_msgs = []
    # Buffer for consecutive tool messages (must merge into one user message)
    tool_buf = []

    def _flush_tools():
        if not tool_buf:
            return
        content = []
        for tm in tool_buf:
            raw = tm.get('content', '')
            try:
                cdata = json.loads(raw) if isinstance(raw, str) else raw
            except json.JSONDecodeError:
                cdata = raw
            content.append({
                'type': 'tool_result',
                'tool_use_id': tm.get('tool_call_id', ''),
                'content': str(cdata)[:50000],
            })
        anth_msgs.append({'role': 'user', 'content': content})
        tool_buf.clear()

    for m in messages:
        role = m.get('role', '')
        if role == 'system':
            system_parts.append(m.get('content', ''))
        elif role == 'tool':
            tool_buf.append(m)
        elif role in ('user', 'assistant'):
            _flush_tools()
            content = []
            text = m.get('content', '')
            if text:
                content.append({'type': 'text', 'text': text})
            for tc in m.get('tool_calls', []):
                fn = tc.get('function', {})
                try:
                    inp = json.loads(fn.get('arguments', '{}'))
                except json.JSONDecodeError:
                    inp = {}
                content.append({'type': 'tool_use', 'id': tc.get('id', ''),
                                'name': fn.get('name', ''), 'input': inp})
            anth_msgs.append({'role': role, 'content': content})
    _flush_tools()
    body = {'model': model, 'max_tokens': 4096, 'stream': stream, 'messages': anth_msgs}
    if system_parts:
        body['system'] = '\n'.join(system_parts)
    if tools:
        at = []
        for t in tools:
            fn = t.get('function', {})
            at.append({'name': fn.get('name', ''), 'description': fn.get('description', ''),
                       'input_schema': fn.get('parameters', {})})
        body['tools'] = at
    url = f'{base_url}/v1/messages'
    headers = {'Content-Type': 'application/json', 'x-api-key': api_key,
               'anthropic-version': '2023-06-01'}
    return url, body, headers


def _stream_sse(messages, tools, api_key, model, base_url, temperature, api_type):
    """Unified SSE reader — yields OpenAI-style delta chunks."""
    if api_type == 'anthropic':
        url, body, headers = _build_anthropic_request(
            messages, tools, model, api_key, base_url, temperature, stream=True)
    else:
        url = f'{base_url}/chat/completions'
        body = {'model': model, 'messages': messages, 'temperature': temperature, 'stream': True}
        if tools:
            body['tools'] = tools
            body['tool_choice'] = 'auto'
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}

    if 'localhost' in url or '127.0.0.1' in url:
        import urllib.request as _ur2
        _opener = _ur2.build_opener(_ur2.ProxyHandler({})).open
    else:
        _opener = _urlopen
    req = _Req(url, data=json.dumps(body).encode(), headers=headers, method='POST')
    try:
        with _opener(req, timeout=120) as resp:
            while True:
                line = resp.readline()
                if not line:
                    break
                ld = line.decode('utf-8', errors='replace').rstrip('\r\n')
                if not ld:
                    continue
                if api_type == 'anthropic':
                    if not ld.startswith('data: '):
                        continue
                    try:
                        data = json.loads(ld[6:])
                    except json.JSONDecodeError:
                        continue
                    ev = data.get('type', '')
                    if ev == 'content_block_start':
                        block = data.get('content_block', {})
                        if block.get('type') == 'text':
                            yield {'choices': [{'delta': {'content': block.get('text', '')}}]}
                        elif block.get('type') == 'tool_use':
                            idx_val = data.get('index', 0)
                            yield {'choices': [{'delta': {'tool_calls': [{
                                'index': idx_val,
                                'id': block.get('id', ''),
                                'type': 'function',
                                'function': {'name': block.get('name', ''), 'arguments': ''},
                            }]}}]}
                    elif ev == 'content_block_delta':
                        delta = data.get('delta', {})
                        if delta.get('type') == 'text_delta':
                            yield {'choices': [{'delta': {'content': delta.get('text', '')}}]}
                        elif delta.get('type') == 'input_json_delta':
                            yield {'choices': [{'delta': {'tool_calls': [{
                                'index': data.get('index', 0),
                                'function': {'arguments': delta.get('partial_json', '')},
                            }]}}]}
                else:
                    if not ld.startswith('data: '):
                        continue
                    ds = ld[6:].strip()
                    if ds == '[DONE]':
                        break
                    try:
                        yield json.loads(ds)
                    except json.JSONDecodeError:
                        continue
    except _URLErr as e:
        err = ''
        try:
            err = e.read().decode('utf-8', errors='replace') if hasattr(e, 'read') else str(e)
        except Exception:
            err = str(e)
        err = _re.sub(r'sk-[A-Za-z0-9]{10,}', 'sk-***', err)
        yield {'error': err[:300]}
    except Exception as e:
        yield {'error': str(e)[:300]}


# ── Public API ────────────────────────────────────────────────

def process_chat(messages, real_path, api_key, model=DEFAULT_MODEL,
                 base_url=DEFAULT_BASE_URL, temperature=DEFAULT_TEMPERATURE):
    """Process a chat request. Delegates to Agent Engine."""
    return _agent_process_chat(
        messages=messages, real_path=real_path, api_key=api_key,
        model=model, base_url=base_url, temperature=temperature,
        max_iterations=MAX_TOOL_ITERATIONS,
    )


def process_chat_streaming(messages, real_path, api_key, model=DEFAULT_MODEL,
                            base_url=DEFAULT_BASE_URL, temperature=DEFAULT_TEMPERATURE):
    """Streaming chat — delegates to agent.process_chat_streaming()."""
    from agent import process_chat_streaming as _stream
    # Cast to strings for json serialization
    for event in _stream(
        messages=messages, real_path=real_path, api_key=api_key,
        model=model, base_url=base_url, temperature=temperature,
        max_iterations=MAX_TOOL_ITERATIONS,
    ):
        yield {'event': event['event'], 'data': json.dumps(event['data'], ensure_ascii=False, default=str)}


def process_literature_chat_streaming(messages, api_key, context='',
                                       model=DEFAULT_MODEL,
                                       base_url=DEFAULT_BASE_URL,
                                       temperature=DEFAULT_TEMPERATURE):
    """Literature streaming — delegates to agent.process_chat_streaming() with tools_filter."""
    from agent import process_chat_streaming as _stream
    msgs = list(messages)
    if context:
        for i, m in enumerate(msgs):
            if m.get('role') == 'user':
                msgs[i] = dict(m, content="[Tissue Context: " + context + "]\n" + m["content"])
                break
    for event in _stream(
        messages=msgs, real_path='', api_key=api_key,
        model=model, base_url=base_url, temperature=temperature,
        max_iterations=MAX_LITERATURE_ITERATIONS,
        tools_filter=['web_search', 'gene_info'],
    ):
        yield {'event': event['event'], 'data': json.dumps(event['data'], ensure_ascii=False, default=str)}
    import json, urllib.request, urllib.error
    from skills import get_openai_tools, get_skill, SKILL_REGISTRY
    from agent.memory import LayeredMemory

    tissue_context = f'当前组织/疾病上下文: {context}\n\n' if context else ''
    system_prompt = LITERATURE_SYSTEM_PROMPT + '\n\n' + tissue_context

    user_msg = ""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            user_msg = msg.get("content", ""); break

    memory = LayeredMemory()
    session_id = 'literature-' + (context.replace(' ', '_')[:48] if context else 'default')
    past_facts = memory.recall(session_id, max_results=5, query=user_msg)
    memory_context = memory.format_for_prompt(past_facts)
    if memory_context:
        heading = '\n\n## 历史对话中的关键信息'
        system_prompt += heading + memory_context

    all_tools = get_openai_tools()
    tools = [t for t in all_tools if t['function']['name'] == 'web_search']
    tools += [t for t in all_tools if t['function']['name'] == 'gene_info']

    working_messages = list(messages)
    if not working_messages or working_messages[0].get('role') != 'system':
        working_messages.insert(0, {'role': 'system', 'content': system_prompt})
    else:
        working_messages[0] = {'role': 'system', 'content': system_prompt}

    _, api_type = _api_url(base_url)

    for iteration in range(MAX_LITERATURE_ITERATIONS):
        collected_content = ''
        collected_tc: dict[int, dict] = {}
        try:
            for chunk in _stream_sse(working_messages, tools, api_key, model, base_url, temperature, api_type):
                if 'error' in chunk:
                    yield {'event': 'error', 'data': json.dumps({'error': chunk['error']})}; return
                delta = chunk.get('choices', [{}])[0].get('delta', {})
                if delta.get('content'):
                    collected_content += delta['content']
                    yield {'event': 'message', 'data': json.dumps({'content': delta['content']})}
                if delta.get('tool_calls'):
                    for td in delta['tool_calls']:
                        idx = td.get('index', 0)
                        if idx not in collected_tc:
                            collected_tc[idx] = {'id': '', 'function': {'name': '', 'arguments': ''}}
                        e = collected_tc[idx]
                        if td.get('id'): e['id'] = td['id']
                        if td.get('function', {}).get('name'): e['function']['name'] += td['function']['name']
                        if td.get('function', {}).get('arguments'): e['function']['arguments'] += td['function']['arguments']
        except Exception as e:
            yield {'event': 'error', 'data': json.dumps({'error': f'API error: {str(e)[:200]}'})}; return

        yield {'event': 'turn_complete', 'data': json.dumps({'content': collected_content})}
        tcl = list(collected_tc.values())
        if not tcl:
            memory.extract_and_store(session_id, working_messages)
            yield {'event': 'done', 'data': json.dumps({'final': True})}; return

        working_messages.append({'role': 'assistant', 'content': collected_content,
            'tool_calls': [{'id': t.get('id', f'c_{i}'), 'type': 'function',
                'function': {'name': t['function'].get('name', ''), 'arguments': t['function'].get('arguments', '{}')}}
                for i, t in enumerate(tcl)]})

        for i, t in enumerate(tcl):
            fn = t.get('function', {}).get('name', '')
            yield {'event': 'tool_call', 'data': json.dumps({'name': fn, 'args': t.get('function', {}).get('arguments', '{}')})}

        _tool_results: dict[int, dict] = {}
        try:
            from concurrent.futures import ThreadPoolExecutor, as_completed as _ac_s, TimeoutError as _te
            with ThreadPoolExecutor(max_workers=3) as pool:
                def _run_one(i, t):
                    skill = get_skill(t.get('function', {}).get('name', ''))
                    args = json.loads(t.get('function', {}).get('arguments', '{}') or '{}')
                    try:
                        result = skill.func(**args) if skill else None
                        return i, {'name': t['function']['name'], 'result': result, 'error': None}
                    except Exception as e:
                        return i, {'name': t['function']['name'], 'result': None, 'error': str(e)}
                futures = {pool.submit(_run_one, i, t): i for i, t in enumerate(tcl)}
                for future in _ac_s(futures):
                    try:
                        i, tr = future.result(timeout=30)
                    except _te:
                        i = futures.get(future, -1)
                        if i >= 0:
                            tr = {'name': tcl[i].get('function', {}).get('name', ''),
                                  'result': None, 'error': 'tool timeout (30s)'}
                        else:
                            continue
                    _tool_results[i] = tr
                    yield {'event': 'tool_result', 'data': json.dumps(tr, default=str, ensure_ascii=False)}

        except Exception as e:
            yield {'event': 'error', 'data': json.dumps({'error': f'Tool exec failed: {str(e)[:200]}'})}
            return

        for i in sorted(_tool_results.keys()):
            tr = _tool_results[i]
            fn = tr['name']
            args = json.loads(tcl[i].get('function', {}).get('arguments', '{}') or '{}')
            if tr['error']:
                rc = f'Error: {tr["error"]}'
            else:
                rc = json.dumps(tr['result'], ensure_ascii=False, default=str)
            working_messages.append({'role': 'tool', 'tool_call_id': tcl[i].get('id', f'c_{i}'), 'content': rc[:50000]})
            try:
                memory.record_tool_call(session_id, fn, args, tr['result'])
            except Exception:
                pass
        yield {'event': 'status', 'data': json.dumps({'stage': 'analyzing', 'message': '正在分析搜索结果...'})}

        # Heuristic evaluator: if enough results collected, force conclusion
        _total = sum(
            len(tr.get('result', {}).get('results', []))
            for tr in _tool_results.values()
            if isinstance(tr.get('result'), dict)
        )
        if _total >= 10 and iteration >= 1:
            working_messages.append({
                'role': 'user',
                'content': '搜索结果已足够，请综合生成完整分析报告，不要再调工具。'
            })

    memory.extract_and_store(session_id, working_messages)
    yield {'event': 'done', 'data': json.dumps({'final': True, 'warning': 'Max iterations reached'})}
