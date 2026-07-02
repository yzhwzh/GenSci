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
MAX_LITERATURE_ITERATIONS = 3

LITERATURE_SYSTEM_PROMPT = """你是一个专业的生物医学文献调研助手，专注于单细胞组学领域的文献检索与分析。

## 核心能力

1. **文献检索**：使用 web_search 工具搜索用户指定疾病/组织的研究论文
   - 对学术文献使用 mode='literature'（自动搜索 EuropePMC + Crossref + arXiv）
   - 对数据集、项目信息等使用 mode='general'（网络搜索）
   - 多角度搜索以全面覆盖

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
   - 例如 query="IPF 单细胞研究" 和 query="IPF GEO 数据集" 同时搜索
3. 这样所有搜索可以并行执行，大幅提高响应速度
4. 收到所有结果后，综合生成回答"""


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
    """Streaming chat with intent-based skill retrieval + memory. (Inline implementation.)"""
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

    # Memory: recall past facts from this dataset session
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
                while True:
                    line = resp.readline()
                    if not line: break
                    ld = line.decode('utf-8', errors='replace').rstrip('\r\n')
                    if not ld or not ld.startswith('data: '): continue
                    data_str = ld[6:]
                    if data_str.strip() == '[DONE]': break
                    try: data = json.loads(data_str)
                    except json.JSONDecodeError: continue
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
            memory.extract_and_store(session_id, working_messages)
            yield {'event': 'done', 'data': json.dumps({'final': True})}; return

        working_messages.append({'role': 'assistant', 'content': collected_content,
            'tool_calls': [{'id': t.get('id', f'c_{i}'), 'type': 'function',
                'function': {'name': t['function'].get('name', ''), 'arguments': t['function'].get('arguments', '{}')}}
                for i, t in enumerate(tcl)]})

        for i, t in enumerate(tcl):
            fn = t.get('function', {}).get('name', '')
            yield {'event': 'tool_call', 'data': json.dumps({'name': fn, 'args': t.get('function', {}).get('arguments', '{}')})}

        # Execute all tools in parallel
        from concurrent.futures import ThreadPoolExecutor as _TPE, as_completed as _AC
        _tool_results: dict[int, dict] = {}
        with _TPE(max_workers=3) as pool:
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
            futures = {pool.submit(_run_one, i, t): i for i, t in enumerate(tcl)}
            for future in _AC(futures):
                i, tr = future.result()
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
    """Streaming literature research chat — uses only web_search tool.

    No real_path needed — literature search is dataset-independent.
    """
    import json, urllib.request, urllib.error
    from skills import get_openai_tools, get_skill, SKILL_REGISTRY
    from agent.memory import LayeredMemory

    # Build context-aware system prompt
    tissue_context = f'当前组织/疾病上下文: {context}\n\n' if context else ''
    system_prompt = LITERATURE_SYSTEM_PROMPT + '\n\n' + tissue_context

    user_msg = ""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            user_msg = msg.get("content", ""); break

    # Memory: store facts about this literature session
    memory = LayeredMemory()
    session_id = 'literature-' + (context.replace(' ', '_')[:48] if context else 'default')
    past_facts = memory.recall(session_id, max_results=5, query=user_msg)
    memory_context = memory.format_for_prompt(past_facts)
    if memory_context:
        heading = '\n\n## 历史对话中的关键信息'
        system_prompt += heading + memory_context

    # Only expose web_search tool
    all_tools = get_openai_tools()
    tools = [t for t in all_tools if t['function']['name'] == 'web_search']
    tools += [t for t in all_tools if t['function']['name'] == 'gene_info']

    working_messages = list(messages)
    if not working_messages or working_messages[0].get('role') != 'system':
        working_messages.insert(0, {'role': 'system', 'content': system_prompt})
    else:
        working_messages[0] = {'role': 'system', 'content': system_prompt}

    for iteration in range(MAX_LITERATURE_ITERATIONS):
        url = f"{base_url.rstrip('/')}/chat/completions"
        body = {'model': model, 'messages': working_messages, 'temperature': temperature, 'stream': True}
        if tools:
            body['tools'] = tools
            body['tool_choice'] = 'auto'

        req = urllib.request.Request(url, data=json.dumps(body).encode(),
            headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}, method='POST')

        collected_content = ''
        collected_tc: dict[int, dict] = {}
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                while True:
                    line = resp.readline()
                    if not line: break
                    ld = line.decode('utf-8', errors='replace').rstrip('\r\n')
                    if not ld or not ld.startswith('data: '): continue
                    data_str = ld[6:]
                    if data_str.strip() == '[DONE]': break
                    try: data = json.loads(data_str)
                    except json.JSONDecodeError: continue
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
            memory.extract_and_store(session_id, working_messages)
            yield {'event': 'done', 'data': json.dumps({'final': True})}; return

        working_messages.append({'role': 'assistant', 'content': collected_content,
            'tool_calls': [{'id': t.get('id', f'c_{i}'), 'type': 'function',
                'function': {'name': t['function'].get('name', ''), 'arguments': t['function'].get('arguments', '{}')}}
                for i, t in enumerate(tcl)]})

        # Phase 1: yield all tool_call events (user sees what's being searched)
        for i, t in enumerate(tcl):
            fn = t.get('function', {}).get('name', '')
            yield {'event': 'tool_call', 'data': json.dumps({'name': fn, 'args': t.get('function', {}).get('arguments', '{}')})}

        # Phase 2: execute all tools in PARALLEL (biggest perf win)
        from concurrent.futures import ThreadPoolExecutor, as_completed as _as_completed
        _tool_results: dict[int, dict] = {}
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
            for future in _as_completed(futures):
                i, tr = future.result()
                _tool_results[i] = tr
                yield {'event': 'tool_result', 'data': json.dumps(tr, default=str, ensure_ascii=False)}

        # Phase 3: append results to working_messages (in original order)
        for i in sorted(_tool_results.keys()):
            tr = _tool_results[i]
            fn = tr['name']
            args = json.loads(tcl[i].get('function', {}).get('arguments', '{}') or '{}')
            if tr['error']:
                rc = f'Error: {tr["error"]}'
            else:
                rc = json.dumps(tr['result'], ensure_ascii=False, default=str)
            working_messages.append({'role': 'tool', 'tool_call_id': tcl[i].get('id', f'c_{i}'), 'content': rc[:50000]})
            memory.record_tool_call(session_id, fn, args, tr['result'])
        yield {'event': 'status', 'data': json.dumps({'stage': 'analyzing', 'message': '正在分析搜索结果...'})}
    # Store conversation facts
    memory.extract_and_store(session_id, working_messages)
    yield {'event': 'done', 'data': json.dumps({'final': True, 'warning': 'Max iterations reached'})}
