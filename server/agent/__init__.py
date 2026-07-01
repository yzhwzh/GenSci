"""GenSci Agent Engine — orchestrates the LLM agent pipeline.

Flow: classify intent → retrieve relevant skills → assemble prompt → execute
"""
from __future__ import annotations
import json
import traceback

from .intent import classify
from .retriever import SkillRetriever
from .prompt import assemble_prompt
from .memory import LayeredMemory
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

    # 3. Retrieve relevant skills
    retriever = _ensure_retriever()
    relevant_skills = retriever.retrieve(user_msg, intent=intent, top_n=7)

    # 4. Build dynamic prompt (with memory)
    system_prompt = assemble_prompt(user_msg, intent=intent, skills=relevant_skills, memory=past_facts)

    # 5. Prepare working messages
    working_messages = list(messages)
    if not working_messages or working_messages[0].get('role') != 'system':
        working_messages.insert(0, {'role': 'system', 'content': system_prompt})
    else:
        working_messages[0] = {'role': 'system', 'content': system_prompt}

    # 6. Build tools list (only from retrieved skills, not all 22)
    all_openai_tools = get_openai_tools()
    retrieved_names = {s['name'] for s in relevant_skills}
    tools = [t for t in all_openai_tools if t['function']['name'] in retrieved_names]

    # 7. Tool-calling loop
    all_tool_results = []

    for iteration in range(max_iterations):
        response = _call_llm(base_url, model, api_key, working_messages, tools, temperature)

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
            # Store conversation facts
            memory.extract_and_store(session_id, working_messages)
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

    memory.extract_and_store(session_id, working_messages)
    return {
        'content': 'Analysis reached maximum iteration limit.',
        'tool_results': all_tool_results,
        'iterations': max_iterations,
        'intent': intent,
    }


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


def _call_llm(
    base_url: str, model: str, api_key: str,
    messages: list[dict], tools: list[dict], temperature: float,
) -> dict:
    """Call an OpenAI-compatible chat API."""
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
