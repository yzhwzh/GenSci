#!/usr/bin/env python3
"""LLM Proxy — thin wrapper around the Agent Engine.

Compatibility shim: maintains the same API contract as V3,
but delegates all logic to the agent pipeline.
"""
from __future__ import annotations
from agent import process_chat as _agent_process_chat

DEFAULT_BASE_URL = 'https://api.deepseek.com'
DEFAULT_MODEL = 'deepseek-chat'
DEFAULT_TEMPERATURE = 0.7
MAX_TOOL_ITERATIONS = 5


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
    """Streaming chat with intent-based skill retrieval. (Inline implementation.)"""
    import json, urllib.request, urllib.error
    from skills import get_openai_tools, SKILL_REGISTRY, get_skill
    from agent.intent import classify
    from agent.retriever import SkillRetriever
    from agent.prompt import assemble_prompt

    user_msg = ''
    for msg in reversed(messages):
        if msg.get('role') == 'user':
            user_msg = msg.get('content', ''); break
    intent_result = classify(user_msg)
    intent = intent_result['intent']

    retriever = SkillRetriever()
    retriever.build_index(SKILL_REGISTRY)
    relevant_skills = retriever.retrieve(user_msg, intent=intent, top_n=7)
    system_prompt = assemble_prompt(user_msg, intent=intent, skills=relevant_skills)

    all_tools = get_openai_tools()
    retrieved_names = {s['name'] for s in relevant_skills}
    tools = [t for t in all_tools if t['function']['name'] in retrieved_names]

    working_messages = list(messages)
    if not working_messages or working_messages[0].get('role') != 'system':
        working_messages.insert(0, {'role': 'system', 'content': system_prompt})
    else:
        working_messages[0] = {'role': 'system', 'content': system_prompt}

    for iteration in range(MAX_TOOL_ITERATIONS):
        url = f"{base_url.rstrip('/')}/chat/completions"
        body = {'model': model, 'messages': working_messages, 'temperature': temperature, 'stream': True}
        if tools:
            body['tools'] = tools; body['tool_choice'] = 'auto'

        req = urllib.request.Request(url, data=json.dumps(body).encode(),
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}, method='POST')

        collected_content = ''
        collected_tc: dict[int, dict] = {}
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw_buf = b''
                while True:
                    raw_buf += resp.read(1)
                    if not raw_buf: break
                    if raw_buf.endswith(b'\n\n'):
                        text = raw_buf.decode('utf-8')
                        raw_buf = b''
                        for line in text.strip().split('\n'):
                            if not line.startswith('data: '): continue
                            ds = line[6:]
                            if ds.strip() == '[DONE]': break
                            try: data = json.loads(ds)
                            except: continue
                            delta = data.get('choices', [{}])[0].get('delta', {})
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
        except urllib.error.URLError as e:
            err_body = e.read().decode('utf-8', errors='replace') if hasattr(e, 'read') else str(e)
            yield {'event': 'error', 'data': json.dumps({'error': f'LLM API error: {err_body[:200]}'})}; return
        except Exception as e:
            yield {'event': 'error', 'data': json.dumps({'error': f'Request failed: {e}'})}; return

        yield {'event': 'turn_complete', 'data': json.dumps({'content': collected_content})}
        tcl = list(collected_tc.values())
        if not tcl:
            yield {'event': 'done', 'data': json.dumps({'final': True})}; return

        working_messages.append({'role': 'assistant', 'content': collected_content,
            'tool_calls': [{'id': t.get('id', f'c_{i}'), 'type': 'function',
                'function': {'name': t['function'].get('name', ''), 'arguments': t['function'].get('arguments', '{}')}}
                for i, t in enumerate(tcl)]})

        for i, t in enumerate(tcl):
            fn = t.get('function', {}).get('name', '')
            yield {'event': 'tool_call', 'data': json.dumps({'name': fn, 'args': t.get('function', {}).get('arguments', '{}')})}
            skill = get_skill(fn)
            args = json.loads(t.get('function', {}).get('arguments', '{}') or '{}')
            if skill and 'real_path' in {p.name for p in skill.params}:
                args['real_path'] = real_path
            try:
                result = skill.func(**args) if skill else None
                yield {'event': 'tool_result', 'data': json.dumps({'name': fn, 'result': result, 'error': None}, default=str, ensure_ascii=False)}
                rc = json.dumps(result, ensure_ascii=False, default=str)
            except Exception as e:
                yield {'event': 'tool_result', 'data': json.dumps({'name': fn, 'result': None, 'error': str(e)}, default=str, ensure_ascii=False)}
                rc = f'Error: {e}'
            working_messages.append({'role': 'tool', 'tool_call_id': t.get('id', f'c_{i}'), 'content': rc[:50000]})

    yield {'event': 'done', 'data': json.dumps({'final': True, 'warning': 'Max iterations reached'})}
