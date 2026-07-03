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

LITERATURE_SYSTEM_PROMPT = """你是一个专业的生物医学文献调研助手，专注于单细胞组学领域的文献检索与分析。

## 核心能力

1. **文献检索**：使用 web_search 工具搜索用户指定疾病/组织的研究论文
   - 优先使用 mode='literature'（自动搜索 EuropePMC + Crossref + arXiv，涵盖生物医学文献和数据集信息）
   - mode='general'（DuckDuckGo）在当前网络环境下不可用，不要使用
   - 所有查询先用 literature 模式，包括找数据集、GEO编号、项目信息等
   - 多角度搜索以全面覆盖（使用不同关键词调多次 web_search）

2. **数据资源识别**：
   - 搜索公开可下载的数据集（GEO、ArrayExpress 等）
   - 识别哪些研究数据已公开、哪些可通过申请获取
   - 告知用户 GenSci 平台现有的数据覆盖情况

3. **综合分析**：
   - 研究现状总结与发展脉络
   - 关键发现对比
   - 可用数据资源清单
   - 研究空白与未来方向建议

4. **结论性综述**：
   - 对多篇文献进行横向比较（方法、结论、数据质量）
   - 不同研究方案的优缺点对比
   - 研究证据等级评估
   - 综合建议

## 数据获取渠道

如果用户发现某些研究数据不在 GenSci 平台上、且希望分析这些数据：
- 建议用户发送邮件至 chenyunqin01@genscigroup.com / yuanwuzhou@genscigroup.com
- 说明：后台团队会处理数据清洗、格式转换、质量控制后上线到平台供分析

## 回答要求
- 基于搜索结果给出清晰、结构化的中文回答
- 重要结论标注来源文献和可靠度
- 如果没有找到相关信息，如实告知用户
- 对搜索结果进行归类整理，不要简单罗列

## 并行搜索策略（重要）

如果用户的提问涉及多个子问题（如"有哪些研究和数据"），你应该：
1. **拆解问题**：识别出 2-3 个独立的搜索方向
2. **一次性搜索**：在同一个 LLM 响应中同时调用 web_search 多次（每次不同 query）
3. 收到所有结果后，**综合生成回答**，不要继续搜索

## 迭代次数限制
- 你最多有 6 轮对话迭代，每轮可调多个工具
- **至少留 1 轮给最终结论**，不要把所有迭代都用于搜索
- 搜索 1-2 轮得到足够信息后，立即生成综合分析回答"""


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
    """Streaming chat with intent-based skill retrieval + memory."""
    import json, urllib.request, urllib.error
    from skills import get_openai_tools, SKILL_REGISTRY, get_skill
    from agent.intent import classify
    from agent.retriever import SkillRetriever
    from agent.prompt import assemble_prompt
    from agent.memory import LayeredMemory

    user_msg = ''
    for msg in reversed(messages):
        if msg.get('role') == 'user':
            user_msg = msg.get('content', ''); break
    intent_result = classify(user_msg)
    intent = intent_result['intent']

    retriever = SkillRetriever()
    retriever.build_index(SKILL_REGISTRY)
    relevant_skills = retriever.retrieve(user_msg, intent=intent, top_n=7)

    memory = LayeredMemory()
    session_id = real_path if real_path else 'default'
    past_facts = memory.recall(session_id, max_results=5, query=user_msg)

    system_prompt = assemble_prompt(user_msg, intent=intent, skills=relevant_skills, memory=past_facts)

    all_tools = get_openai_tools()
    retrieved_names = {s['name'] for s in relevant_skills}
    tools = [t for t in all_tools if t['function']['name'] in retrieved_names]

    working_messages = list(messages)
    if not working_messages or working_messages[0].get('role') != 'system':
        working_messages.insert(0, {'role': 'system', 'content': system_prompt})
    else:
        working_messages[0] = {'role': 'system', 'content': system_prompt}

    _, api_type = _api_url(base_url)

    for iteration in range(MAX_TOOL_ITERATIONS):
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
        with ThreadPoolExecutor(max_workers=3) as pool:
            def _run_one(i, t):
                skill = get_skill(t.get('function', {}).get('name', ''))
                args = json.loads(t.get('function', {}).get('arguments', '{}') or '{}')
                if skill and 'real_path' in {p.name for p in skill.params}:
                    args['real_path'] = real_path
                try:
                    result = skill.func(**args) if skill else None
                    return i, {'name': t['function']['name'], 'result': result, 'error': None}
                except Exception as e:
                    return i, {'name': t['function']['name'], 'result': None, 'error': str(e)}
            from concurrent.futures import ThreadPoolExecutor, as_completed as _ac_s, TimeoutError as _te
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

        for i in sorted(_tool_results.keys()):
            tr = _tool_results[i]
            fn = tr['name']
            args = json.loads(tcl[i].get('function', {}).get('arguments', '{}') or '{}')
            _sk = get_skill(fn)
            if _sk and 'real_path' in {p.name for p in _sk.params}:
                args['real_path'] = real_path
            if tr['error']:
                rc = f'Error: {tr["error"]}'
            else:
                rc = json.dumps(tr['result'], ensure_ascii=False, default=str)
            memory.record_tool_call(session_id, fn, args, tr['result'])
            working_messages.append({'role': 'tool', 'tool_call_id': tcl[i].get('id', f'c_{i}'), 'content': rc[:50000]})

    memory.extract_and_store(session_id, working_messages)
    yield {'event': 'done', 'data': json.dumps({'final': True, 'warning': 'Max iterations reached'})}


def process_literature_chat_streaming(messages, api_key, context='',
                                       model=DEFAULT_MODEL,
                                       base_url=DEFAULT_BASE_URL,
                                       temperature=DEFAULT_TEMPERATURE):
    """Streaming literature research chat — uses only web_search tool."""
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

        # Track total results across iterations — force conclusion when enough
        _total_results = 0
        for tr in _tool_results.values():
            if tr.get('result') and isinstance(tr['result'], dict):
                _total_results += len(tr['result'].get('results', []))
        if _total_results >= 10 and iteration >= 1:
            working_messages.append({
                'role': 'user',
                'content': '搜索结果已足够，请立即综合生成完整分析报告，不要调任何工具。'
            })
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

    memory.extract_and_store(session_id, working_messages)
    yield {'event': 'done', 'data': json.dumps({'final': True, 'warning': 'Max iterations reached'})}
