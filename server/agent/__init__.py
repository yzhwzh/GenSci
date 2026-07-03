"""GenSci Agent Engine — orchestrates the LLM agent pipeline.

Flow: classify intent → retrieve relevant skills → assemble prompt → execute
"""
from __future__ import annotations
import json
import time
import traceback

from .intent import classify
from .retriever import SkillRetriever
from .prompt import assemble_prompt
from .memory import LayeredMemory
from .planner import plan, format_plan_for_prompt
from .evaluator import evaluate, log_request
from skills import get_skill, get_openai_tools, SKILL_REGISTRY

# Global retriever (built once)
_retriever: SkillRetriever | None = None


def _ensure_retriever() -> SkillRetriever:
    global _retriever
    if _retriever is None:
        _retriever = SkillRetriever()
        _retriever.build_index(SKILL_REGISTRY)
    return _retriever


def process_chat(
    messages: list[dict],
    real_path: str,
    api_key: str,
    model: str = 'deepseek-chat',
    base_url: str = 'https://api.deepseek.com',
    temperature: float = 0.7,
    max_iterations: int = 5,
) -> dict:
    """Process a chat request with the full agent pipeline + memory."""
    # 0. Get the user's latest message (for memory recall query)
    user_msg = ''
    for msg in reversed(messages):
        if msg.get('role') == 'user':
            user_msg = msg.get('content', '')
            break

    # 1. Memory setup (use real_path as session_id)
    memory = LayeredMemory()
    session_id = real_path if real_path else 'default'
    past_facts = memory.recall(session_id, max_results=5, query=user_msg)

    # 2. Classify intent
    intent_result = classify(user_msg)
    intent = intent_result['intent']
    user_wants_summary = (intent == 'summary')

    # 3. Planner FIRST: decompose query into sub-tasks (before skill retrieval)
    _plan = plan(user_msg, intent=intent,
                 tools_available=[s['name'] for s in SKILL_REGISTRY.values()],
                 api_key=api_key, base_url=base_url, model=model)
    _plan_injected = False
    plan_text = format_plan_for_prompt(_plan) if _plan.get('tasks') else ''

    # 4. Retrieve relevant skills (now with plan context)
    retriever = _ensure_retriever()
    relevant_skills = retriever.retrieve(user_msg, intent=intent, top_n=7)

    # 5. Build dynamic prompt (with memory + plan)
    system_prompt = assemble_prompt(user_msg, intent=intent, skills=relevant_skills, memory=past_facts)
    if plan_text:
        system_prompt += '\n\n' + plan_text
        _plan_injected = True

    # 6. Build tools list
    all_openai_tools = get_openai_tools()
    retrieved_names = {s['name'] for s in relevant_skills}
    tools = [t for t in all_openai_tools if t['function']['name'] in retrieved_names]

    # 7. Prepare working messages
    working_messages = list(messages)
    if not working_messages or working_messages[0].get('role') != 'system':
        working_messages.insert(0, {'role': 'system', 'content': system_prompt})
    else:
        working_messages[0] = {'role': 'system', 'content': system_prompt}

    # 8. Tool-calling loop
    all_tool_results = []
    _start_time = time.time()

    for iteration in range(max_iterations):
        response = _call_llm(base_url, model, api_key, working_messages, tools, temperature)

        if 'error' in response:
            log_request(session_id, query=user_msg, intent=intent,
                        tool_calls=len(all_tool_results), iterations=iteration + 1,
                        latency_ms=(time.time() - _start_time) * 1000,
                        plan_used=_plan_injected, status='error')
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
            memory.extract_and_store(session_id, working_messages)
            log_request(session_id, query=user_msg, intent=intent,
                        tool_calls=len(all_tool_results), iterations=iteration + 1,
                        latency_ms=(time.time() - _start_time) * 1000,
                        plan_used=_plan_injected)
            return {
                'content': content or '',
                'tool_results': all_tool_results,
                'iterations': iteration + 1,
                'intent': intent,
            }

        # Execute each tool call
        for tc in tool_calls:
            name = tc.get('function', {}).get('name', '')
            # Server-side skip for get_data_summary
            if name == 'get_data_summary' and not user_wants_summary:
                all_tool_results.append({'name': 'get_data_summary', 'args': {},
                                         'result': {'skipped': True},
                                         'error': None})
                working_messages.append({
                    'role': 'tool',
                    'tool_call_id': tc.get('id', f'skip_{len(all_tool_results)-1}'),
                    'content': '{"skipped": true}',
                })
                continue

            tool_result = _execute_tool(tc, real_path)
            all_tool_results.append(tool_result)
            # Zero-cost entity extraction from tool call
            memory.record_tool_call(session_id, name,
                                     tool_result.get('args', {}),
                                     tool_result.get('result'))
            tc_id = tc.get('id', f'call_{len(all_tool_results)-1}')
            result_content = json.dumps(tool_result.get('result', {}), ensure_ascii=False, default=str)
            if tool_result.get('error'):
                result_content = f'Error: {tool_result["error"]}'
            working_messages.append({
                'role': 'tool',
                'tool_call_id': tc_id,
                'content': result_content[:50000],
            })

            # Evaluator: check if search results are sufficient
            if name in ('web_search', 'gene_info'):
                try:
                    ev = evaluate(user_msg, all_tool_results, context=real_path or '')
                    if not ev.get('sufficient') and iteration < max_iterations - 1:
                        nq = ev.get('next_query', '')
                        if nq:
                            working_messages.append({
                                'role': 'user',
                                'content': f'Need more: {nq}',
                            })
                            break
                except Exception:
                    pass  # evaluator failure is non-critical

    memory.extract_and_store(session_id, working_messages)
    log_request(session_id, query=user_msg, intent=intent,
                tool_calls=len(all_tool_results), iterations=iteration + 1,
                latency_ms=(time.time() - _start_time) * 1000,
                plan_used=_plan_injected, status='max_iterations')
    return {
        'content': 'Analysis reached maximum iteration limit.',
        'tool_results': all_tool_results,
        'iterations': max_iterations,
        'intent': intent,
    }


def process_chat_streaming(
    messages: list[dict],
    real_path: str,
    api_key: str,
    model: str = 'deepseek-chat',
    base_url: str = 'https://api.deepseek.com',
    temperature: float = 0.7,
    max_iterations: int = 6,
    tools_filter: list[str] | None = None,
) -> dict:
    """Streaming agent pipeline — yields SSE event dicts.

    Same components as process_chat() but streams events in real-time.
    tools_filter: optional list of tool names to restrict (e.g. ['web_search']).
    """
    from llm_proxy import _stream_sse, _api_url as _api_url_proxy
    from concurrent.futures import ThreadPoolExecutor, as_completed as _ac, TimeoutError as _Timeout
    from skills import SKILL_REGISTRY as _SK_REG, get_skill as _get_skill, get_openai_tools as _get_tools

    user_msg = ''
    for msg in reversed(messages):
        if msg.get('role') == 'user':
            user_msg = msg.get('content', ''); break

    memory = LayeredMemory()
    session_id = real_path if real_path else ('stream-' + (user_msg.replace(' ', '_')[:32] if user_msg else 'default'))
    past_facts = memory.recall(session_id, max_results=5, query=user_msg)

    intent_result = classify(user_msg)
    intent = intent_result['intent']

    # Step 1: Plan FIRST — decompose query into sub-goals (before knowing available skills)
    _plan = plan(user_msg, intent=intent, tools_available=[s['name'] for s in _SK_REG.values()])
    plan_text = format_plan_for_prompt(_plan) if _plan.get('tasks') else ''

    # Step 2: Retrieve skills
    retriever = _ensure_retriever()
    relevant_skills = retriever.retrieve(user_msg, intent=intent, top_n=7)
    if tools_filter:
        relevant_skills = [s for s in relevant_skills if s['name'] in tools_filter]
        if not relevant_skills:
            relevant_skills = [s for s_name, s in _SK_REG.items() if s.name in tools_filter]

    system_prompt = assemble_prompt(user_msg, intent=intent, skills=relevant_skills, memory=past_facts)
    if plan_text:
        system_prompt += '\n\n' + plan_text

    all_openai_tools = _get_tools()
    retrieved_names = {s['name'] for s in relevant_skills} if relevant_skills else set()
    tools = [t for t in all_openai_tools if t['function']['name'] in retrieved_names]

    working_messages = list(messages)
    if not working_messages or working_messages[0].get('role') != 'system':
        working_messages.insert(0, {'role': 'system', 'content': system_prompt})
    else:
        working_messages[0] = {'role': 'system', 'content': system_prompt}

    _, api_type = _api_url_proxy(base_url)
    all_tool_results = []
    _start_time = time.time()

    for iteration in range(max_iterations):
        yield {'event': 'status', 'data': {'stage': 'thinking', 'message': '思考中...'}}
        collected_content = ''
        collected_tc: dict[int, dict] = {}

        iter_tools = tools if iteration < max_iterations - 2 else []

        try:
            for chunk in _stream_sse(working_messages, iter_tools, api_key, model, base_url, temperature, api_type):
                if 'error' in chunk:
                    yield {'event': 'error', 'data': {'error': chunk['error']}}; return
                delta = chunk.get('choices', [{}])[0].get('delta', {})
                if delta.get('content'):
                    collected_content += delta['content']
                    yield {'event': 'message', 'data': {'content': delta['content']}}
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
            yield {'event': 'error', 'data': {'error': f'API error: {str(e)[:200]}'}}; return

        yield {'event': 'turn_complete', 'data': {'content': collected_content}}
        tcl = list(collected_tc.values())

        if not tcl:
            memory.extract_and_store(session_id, working_messages)
            log_request(session_id, query=user_msg, intent=intent,
                        tool_calls=len(all_tool_results), iterations=iteration + 1,
                        latency_ms=(time.time() - _start_time) * 1000)
            yield {'event': 'done', 'data': {'final': True}}; return

        working_messages.append({
            'role': 'assistant', 'content': collected_content,
            'tool_calls': [{'id': t.get('id', f'c_{i}'), 'type': 'function',
                'function': {'name': t['function'].get('name', ''), 'arguments': t['function'].get('arguments', '{}')}}
                for i, t in enumerate(tcl)]})

        for i, t in enumerate(tcl):
            yield {'event': 'tool_call', 'data': {
                'name': t.get('function', {}).get('name', ''),
                'args': t.get('function', {}).get('arguments', '{}')}}

        _tool_results: dict[int, dict] = {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            def _run_one(i, t):
                skill = _get_skill(t.get('function', {}).get('name', ''))
                args = json.loads(t.get('function', {}).get('arguments', '{}') or '{}')
                try:
                    result = skill.func(**args) if skill else None
                    return i, {'name': t['function']['name'], 'result': result, 'error': None}
                except Exception as e:
                    return i, {'name': t['function']['name'], 'result': None, 'error': str(e)}
            futures = {pool.submit(_run_one, i, t): i for i, t in enumerate(tcl)}
            for future in _ac(futures):
                try:
                    i, tr = future.result(timeout=30)
                except _Timeout:
                    i = futures.get(future, -1)
                    if i >= 0:
                        tr = {'name': tcl[i].get('function', {}).get('name', ''),
                              'result': None, 'error': 'tool timeout (30s)'}
                    else:
                        continue
                _tool_results[i] = tr
                yield {'event': 'tool_result', 'data': tr}

        for i in sorted(_tool_results.keys()):
            tr = _tool_results[i]
            t = tcl[i]
            fn = tr['name']
            args = json.loads(t.get('function', {}).get('arguments', '{}') or '{}')
            if tr['error']:
                rc = f'Error: {tr["error"]}'
            else:
                rc = json.dumps(tr['result'], ensure_ascii=False, default=str)
            memory.record_tool_call(session_id, fn, args, tr['result'])
            working_messages.append({'role': 'tool', 'tool_call_id': t.get('id', f'c_{i}'), 'content': rc[:50000]})
            all_tool_results.append(tr)

        yield {'event': 'status', 'data': {'stage': 'analyzing', 'message': '正在分析搜索结果...'}}
        _total = sum(len(tr.get('result', {}).get('results', []))
                      for tr in _tool_results.values() if isinstance(tr.get('result'), dict))
        if _total >= 5 and iteration >= 1:
            working_messages.append({
                'role': 'user',
                'content': '搜索结果已足够，请综合生成完整分析报告，不要再调工具。'})

    memory.extract_and_store(session_id, working_messages)
    log_request(session_id, query=user_msg, intent=intent,
                tool_calls=len(all_tool_results), iterations=max_iterations,
                latency_ms=(time.time() - _start_time) * 1000, status='max_iterations')
    yield {'event': 'done', 'data': {'final': True, 'warning': 'Max iterations reached'}}


def _execute_tool(tool_call: dict, real_path: str) -> dict:
    """Execute a tool call."""
    func_info = tool_call.get('function', {})
    name = func_info.get('name', '')
    try:
        args = json.loads(func_info.get('arguments', '{}'))
    except json.JSONDecodeError:
        args = {}

    skill = get_skill(name)
    if not skill:
        return {'name': name, 'error': f'Unknown skill: {name}', 'result': None}

    if 'real_path' in {p.name for p in skill.params}:
        args['real_path'] = real_path

    try:
        result = skill.func(**args)
        return {'name': name, 'args': args, 'result': result, 'error': None}
    except Exception as e:
        traceback.print_exc()
        return {'name': name, 'args': args, 'result': None, 'error': str(e)}


def _api_url(base_url: str) -> tuple[str, str]:
    """Detect API type from base_url. Returns (base_url, api_type)."""
    bu = base_url.lower()
    if 'anthropic' in bu:
        return (base_url.rstrip('/'), 'anthropic')
    return (base_url.rstrip('/'), 'openai')


def _call_llm(
    base_url: str, model: str, api_key: str,
    messages: list[dict], tools: list[dict], temperature: float,
) -> dict:
    """Call chat API (OpenAI or Anthropic format, auto-detected)."""
    from urllib.request import Request, urlopen
    from urllib.error import URLError

    base, api_type = _api_url(base_url)

    if api_type == 'anthropic':
        # ── Anthropic format ──
        # Convert OpenAI-style messages to Anthropic format
        system_msg = ''
        anthropic_msgs = []
        for m in messages:
            if m.get('role') == 'system':
                system_msg += m.get('content', '') + '\n'
            elif m.get('role') in ('user', 'assistant'):
                content = []
                text = m.get('content', '')
                if text:
                    content.append({'type': 'text', 'text': text})
                # Handle tool_use and tool_result blocks
                for tc in m.get('tool_calls', []):
                    fn = tc.get('function', {})
                    content.append({
                        'type': 'tool_use',
                        'id': tc.get('id', ''),
                        'name': fn.get('name', ''),
                        'input': json.loads(fn.get('arguments', '{}')),
                    })
                anthropic_msgs.append({'role': m['role'], 'content': content})
            elif m.get('role') == 'tool':
                # Find the last assistant message to add tool_result
                tc_id = m.get('tool_call_id', '')
                content_str = m.get('content', '')
                try:
                    content_data = json.loads(content_str) if isinstance(content_str, str) else content_str
                except json.JSONDecodeError:
                    content_data = content_str
                anthropic_msgs.append({
                    'role': 'user',
                    'content': [{
                        'type': 'tool_result',
                        'tool_use_id': tc_id,
                        'content': str(content_data)[:50000],
                    }],
                })

        body = {
            'model': model,
            'max_tokens': 4096,
            'messages': anthropic_msgs,
        }
        if system_msg.strip():
            body['system'] = system_msg.strip()
        # Anthropic doesn't support tool_choice='auto' in the same way
        # Tools are sent as a separate parameter
        if tools:
            anthropic_tools = []
            for t in tools:
                fn = t.get('function', {})
                anthropic_tools.append({
                    'name': fn.get('name', ''),
                    'description': fn.get('description', ''),
                    'input_schema': fn.get('parameters', {}),
                })
            body['tools'] = anthropic_tools

        url = f'{base}/v1/messages'
        headers = {
            'Content-Type': 'application/json',
            'x-api-key': api_key,
            'anthropic-version': '2023-06-01',
        }
    else:
        # ── OpenAI format ──
        url = f'{base}/chat/completions'
        body = {'model': model, 'messages': messages, 'temperature': temperature}
        if tools:
            body['tools'] = tools
            body['tool_choice'] = 'auto'
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}

    try:
        req = Request(url, data=json.dumps(body).encode(), headers=headers, method='POST')
        with urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
            if api_type == 'anthropic':
                # Convert Anthropic response to OpenAI-like format
                content = ''
                tc_list = []
                for block in data.get('content', []):
                    if block.get('type') == 'text':
                        content += block.get('text', '')
                    elif block.get('type') == 'tool_use':
                        tc_list.append({
                            'id': block.get('id', ''),
                            'type': 'function',
                            'function': {
                                'name': block.get('name', ''),
                                'arguments': json.dumps(block.get('input', {})),
                            },
                        })
                msg = {'role': 'assistant', 'content': content}
                if tc_list:
                    msg['tool_calls'] = tc_list
                return {'choices': [{'message': msg}]}
            return data
    except URLError as e:
        try:
            raw = e.read() if hasattr(e, 'read') else str(e).encode()
            error_body = raw.decode('utf-8', errors='replace')
        except Exception:
            error_body = str(e)
        import re as _re
        error_body = _re.sub(r'sk-[A-Za-z0-9]{10,}', 'sk-***', error_body)
        short = error_body[:200]
        return {'error': f'LLM API error ({e.code})' if hasattr(e, 'code') else f'LLM API error: {short}'}
    except Exception as e:
        return {'error': f'Request failed: {str(e)[:200]}'}
