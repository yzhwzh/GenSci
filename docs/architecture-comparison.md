# Claude Code vs GenSci Agent — 架构对比文档

> 生成日期: 2026-07-14
> 对齐目标: GenSci Agent 全面对标 Claude Code 已验证的成熟架构

---

## 目录

1. [架构总览](#1-架构总览)
2. [核心概念名词解释](#2-核心概念名词解释)
3. [Harness — Agent 循环](#3-harness--agent-循环)
4. [Loop 控制 — 迭代与终止](#4-loop-控制--迭代与终止)
5. [工具管理](#5-工具管理)
6. [工具调用优先级](#6-工具调用优先级)
7. [Memory 管理](#7-memory-管理)
8. [Hook 系统](#8-hook-系统)
9. [关键流程节点提示词对比](#9-关键流程节点提示词对比)
10. [差距分析](#10-差距分析)

---

## 1. 架构总览

### Claude Code

```
┌──────────────────────────────────────────────────────────────────┐
│                    QueryEngine.submitMessage()                    │
│  (生命周期管理, SDK 协议, 会话状态)                               │
└─────────────────────────┬────────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────────┐
│  fetchSystemPromptParts()                                        │
│  ┌─────────────┐ ┌──────────┐ ┌───────────┐                     │
│  │ getSystem   │ │ getUser  │ │ getSystem │                     │
│  │ Prompt()    │ │ Context()│ │ Context() │                     │
│  │ (tools,     │ │ (CLAUDE  │ │ (git      │                     │
│  │  model, mcp)│ │ .md,     │ │  status)  │                     │
│  └─────────────┘ │ date)    │ └───────────┘                     │
│                  └──────────┘                                    │
└─────────────────────────┬────────────────────────────────────────┘
                          │ asSystemPrompt()
                          ▼
┌──────────────────────────────────────────────────────────────────┐
│                    query() / queryLoop()                          │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  while (true):                                           │   │
│  │  1. Message prepare (compact, budget, collapse)          │   │
│  │  2. callModel() → Anthropic API (streaming)              │   │
│  │  3. Process assistant response                            │   │
│  │  4. tool_use blocks found?                               │   │
│  │     ├─ Yes → execute tools → append results → continue   │   │
│  │     └─ No  → return { reason: 'completed' }              │   │
│  │  5. Check maxTurns / tokenBudget / hooks                 │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────┬────────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────────┐
│  Tool System (src/Tool.ts + buildTool())                         │
│  ┌─────────────┐ ┌──────────────┐ ┌────────────────────────┐    │
│  │ Core Tools  │ │ MCP Tools   │ │ ToolSearchTool         │    │
│  │ (Bash, Read,│ │ (deferred,  │ │ (discovers deferred    │    │
│  │  Write...)  │ │  lazily     │ │  tools via keyword or  │    │
│  │ alwaysLoad  │ │  loaded via │ │  select: syntax)       │    │
│  │             │ │  tool_ref)  │ │                        │    │
│  └─────────────┘ └──────────────┘ └────────────────────────┘    │
│  ALL tools are Tool[] array, filtered by isDeferredTool()       │
└──────────────────────────────────────────────────────────────────┘
```

### GenSci Agent

```
┌──────────────────────────────────────────────────────────────────┐
│  routes.py: HTTP Handler                                         │
│  ┌──────────────────┐  ┌────────────────────────────┐            │
│  │ POST /api/llm/   │  │ POST /api/llm/literature/ │            │
│  │ chat/stream      │  │ stream                    │            │
│  │ (Free Analysis)  │  │ (Literature)              │            │
│  └────────┬─────────┘  └─────────────┬──────────────┘            │
│           │                          │ inject context             │
└───────────┼──────────────────────────┼───────────────────────────┘
            │                          │
            ▼                          ▼
┌──────────────────────────────────────────────────────────────────┐
│  llm_proxy.py                                                    │
│  process_chat_streaming() / process_literature_chat_streaming()  │
│  (thin delegation shim → SSE format wrapping)                    │
└────────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────┐
│  agent/__init__.py: process_chat_streaming()                      │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  for iteration in range(max_iterations=50):              │   │
│  │  1. assemble_prompt() → build system prompt              │   │
│  │  2. _stream_sse() → DeepSeek API (streaming)             │   │
│  │  3. Process assistant response                            │   │
│  │  4. tool_calls found?                                     │   │
│  │     ├─ Yes → execute tools (ThreadPool, 3 workers)        │   │
│  │     │        → append results → continue                  │   │
│  │     └─ No  → yield done → return                          │   │
│  │  5. Near-limit nudge (iter >= max-3)                      │   │
│  └──────────────────────────────────────────────────────────┘   │
└────────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────┐
│  Tool System (core/tool.py)                                      │
│  ┌─────────────┐ ┌──────────────┐ ┌────────────────────────┐    │
│  │ Core Tools  │ │ MCP Tools   │ │ ToolSearchTool         │    │
│  │ (shell,     │ │ (not         │ │ (searches ALL_TOOLS    │    │
│  │  skill,     │ │  deferred,  │ │  by is_deferred flag)   │    │
│  │  memory*)   │ │  full schema│ │                        │    │
│  │             │ │  in fn call) │ │                        │    │
│  └─────────────┘ └──────────────┘ └────────────────────────┘    │
│  ALL TOOLS is list[Tool], unified registry                       │
└──────────────────────────────────────────────────────────────────┘
```

---

## 2. 核心概念名词解释

### Harness（代理引擎）

| 概念 | 说明 |
|------|------|
| **Harness** | Agent 运行的主循环框架。包含系统提示词组装、LLM 调用、工具执行、结果处理的全流程编排 |
| **Claude Code Harness** | `QueryEngine.submitMessage()` + `queryLoop()` — 三层架构：外层生命周期管理 → 中层 while(true) 循环 → 内层 LLM API 调用 |
| **GenSci Harness** | `process_chat_streaming()` — 单层循环，for-range 迭代，集成在 agent/__init__.py 中，无独立 harness 层 |

### Loop（循环）

| 概念 | 说明 |
|------|------|
| **Turn** | 一次完整的"LLM 请求 → 响应 → 工具执行 → 结果回传"循环 |
| **queryLoop** | Claude Code 的 `while(true)` 主循环。每次 turn 从消息准备、压缩、API 调用到工具执行 |
| **maxTurns** | Claude Code 的安全边界参数。子 agent 默认 200 轮，主线无上限。达到后返回 `reason: 'max_turns'` |
| **max_iterations** | GenSci 的循环安全边界。两个 agent 统一 50 轮（对应 maxTurns）。达到后 yield done with warning |
| **Continue** | Claude Code 的状态转移类型。记录每轮继续的原因（next_turn / max_output_tokens_recovery / token_budget_continuation 等） |
| **Streaming** | SSE（Server-Sent Events）协议流式返回 LLM 响应。两个 agent 均使用 streaming 模式 |

### Hook（钩子）

| 概念 | 说明 |
|------|------|
| **Hook** | 在 Agent 生命周期的特定节点触发的扩展逻辑。用于权限控制、日志、验证等 |
| **PreToolUse** | 工具执行前触发。可拦截、修改输入、允许/拒绝 |
| **PostToolUse** | 工具执行后触发。可注入额外上下文、修改结果 |
| **Stop** | Agent 即将结束响应前触发。可阻止结束、追加内容 |
| **SessionStart** | 会话开始时触发。注入初始上下文、设置监听路径 |

### Tool 管理

| 概念 | 说明 |
|------|------|
| **Tool** | Agent 可调用的功能单元。有 name/description/input_schema/output_schema/call |
| **isDeferred** | 标记工具是否延迟加载。Claude Code 中 MCP 工具默认 deferred，GenSci 中根据 API 协议决定 |
| **tool_reference** | Anthropic API 专有特性。ToolSearchTool 返回 `tool_reference` block，API 自动将工具 schema 注入后续 function calling |
| **alwaysLoad** | 标记工具始终加载，不被 defer。MCP 工具可通过 `_meta['anthropic/alwaysLoad']` 设置 |
| **shouldDefer** | 显式声明工具应被延迟。非 MCP 工具通过此字段 opt-in |

### Memory 管理

| 概念 | 说明 |
|------|------|
| **memdir** | Claude Code 的文件记忆系统。`~/.claude/projects/<project>/memory/` 目录 |
| **MEMORY.md** | 记忆索引文件。列出所有记忆文件的名称和描述。行上限 200，字节上限 25KB |
| **Memory Type** | 记忆类型：`user`（用户画像）、`feedback`（反馈）、`project`（项目）、`reference`（参考） |
| **Memory Prefetch** | 对话开始时后台异步加载相关记忆，不阻塞首轮响应 |

### Skill（技能）

| 概念 | 说明 |
|------|------|
| **Skill** | 可复用的领域能力封装。GenSci 中用 SKILL.md 文件定义，或注册为 callable tool |
| **SKILL.md** | Markdown 格式的技能文档。包含技能描述、使用规则、参数说明 |
| **skill("name")** | 通过 SkillTool 读取技能内容并执行。GenSci 中 SKILL.md-only 技能通过此方式调用 |

---

## 3. Harness — Agent 循环

### Claude Code 的 queryLoop

```
queryLoop()
│
├─ prepareMessages()
│   ├─ snip compact (截断最旧消息)
│   ├─ microcompact (缓存感知压缩)
│   ├─ context collapse (上下文折叠)
│   └─ auto compact (摘要压缩)
│
├─ buildSystemPrompt()
│   ├─ default system prompt (来自 constants/prompts.ts)
│   ├─ user context (CLAUDE.md, 当前日期)
│   └─ system context (git status)
│
├─ callModel() → Anthropic API
│   ├─ tools → toolToAPISchema() (defer/deferred 过滤)
│   ├─ system → buildSystemPromptBlocks() (缓存分块)
│   └─ stream → 实时处理 content + tool_use
│
├─ processAssistantResponse()
│   ├─ 收集 content (给用户的消息)
│   ├─ 提取 tool_use blocks
│   └─ needsFollowUp = hasToolUseBlocks()
│
├─ handleErrors() [if any]
│   ├─ prompt_too_long → collapse drain → reactive compact
│   ├─ max_output_tokens → escalate 64k → recovery msg
│   └─ media_size → reactive compact strip
│
├─ runStopHooks() [if stop hook blocks → return]
│
├─ checkTokenBudget() [if diminishing returns → return]
│
├─ [needsFollowUp?]
│   ├─ YES:
│   │   ├─ executeTools() (并行或流式)
│   │   ├─ generateToolUseSummary()
│   │   ├─ injectAttachments() (memory, skill discovery)
│   │   ├─ checkMaxTurns() [if exceeded → return]
│   │   └─ nextState() → continue
│   │
│   └─ NO: return { reason: 'completed' }
```

### GenSci 的 process_chat_streaming()

```
process_chat_streaming()
│
├─ _init_mcp_tools() [if first call]
│
├─ assemble_prompt()
│   ├─ STATIC_PROMPT (角色定义)
│   ├─ MEMORY_INSTRUCTIONS
│   ├─ 可用技能列表 (scan_skills())
│   └─ intent hints (expression/marker/summary)
│
├─ _stream_sse() → DeepSeek API (OpenAI 格式)
│   ├─ messages + tools (所有 58 个工具的 schema)
│   └─ stream → 实时处理 content + tool_calls delta
│
├─ processAssistantResponse()
│   ├─ 收集 content (SSE message 事件)
│   ├─ 合并 tool_calls delta 流
│   └─ tcl = list(collected_tc.values())
│
├─ [tcl 非空?]
│   ├─ YES:
│   │   ├─ executeTools() (ThreadPool, max_workers=3)
│   │   ├─ run_post_tool() (post-tool hooks)
│   │   ├─ nearLimitNudge() (iter >= max-3 → 注入总结指令)
│   │   └─ continue
│   │
│   └─ NO: yield done → return
│
└─ [loop exit] yield done with warning
```

### 对比

| 特性 | Claude Code | GenSci |
|------|-------------|--------|
| 循环结构 | `while (true)`，State 突变 | `for iteration in range(N)` |
| 消息压缩 | 多层：snip→microcompact→collapse→autocompact | 无压缩 |
| 错误恢复 | prompt_too_long / max_output_tokens 多层兜底 | 仅 API 重试 2 次 (非 streaming) |
| 停止机制 | LLM 不调工具 → `reason: 'completed'` | LLM 不调工具 → `event: done` |
| 安全边界 | `maxTurns` (子 agent 200) + tokenBudget + maxBudgetUsd | `max_iterations=50` |
| Streaming | Anthropic SDK 原生流式 | 自建 SSE + _stream_sse() |
| 依赖注入 | QueryDeps (callModel, microcompact, autocompact, uuid) | 直接 import/调用 |

---

## 4. Loop 控制 — 迭代与终止

### Claude Code

```
queryLoop() Continue/Return 决策树:

LLM API 返回
  ├─ tool_use blocks 存在
  │   ├─ 执行工具
  │   ├─ check maxTurns → 超限则 return {reason: 'max_turns'}
  │   ├─ check tokenBudget → 递减则 return {reason: 'diminishing_returns'}
  │   ├─ check abortSignal → 中断则 return {reason: 'aborted_tools'}
  │   └─ state = {..., transition: {reason: 'next_turn'}} → continue
  │
  └─ tool_use blocks 不存在
      └─ return {reason: 'completed'}
      
外层 QueryEngine 捕获 attachment 'max_turns_reached'
  └─ yield {type: 'result', subtype: 'error_max_turns'}
```

### GenSci

```
process_chat_streaming() 终止决策:

LLM API 返回 (一轮 streaming 完成)
  ├─ collected_tc 非空 (有 tool_calls)
  │   ├─ 执行工具 (ThreadPool)
  │   ├─ run_post_tool() hooks
  │   ├─ near-limit nudge: iter >= max_iterations - 3
  │   │   └─ inject "请立即总结" 消息
  │   └─ continue 进入下一轮
  │
  └─ collected_tc 为空 (无 tool_calls)
      ├─ yield {event: 'done', data: {final: true}}
      └─ return 正常结束

循环自然结束 (iter >= max_iterations)
  └─ yield {event: 'done', data: {final: true, warning: 'Max iterations reached'}}
```

### 对比

| 特性 | Claude Code | GenSci |
|------|-------------|--------|
| 正常终止 | LLM 无 tool_use → `reason: 'completed'` | LLM 无 tool_calls → `done final: true` |
| 超限终止 | `maxTurns` 超限 → `error_max_turns` | `max_iterations` 超限 → `done warning` |
| Token Budget | ✅ 有。diminishing returns 提前停 | ❌ 无 |
| Budget USD | ✅ `maxBudgetUsd` 硬上限 | ❌ 无 |
| Abort 信号 | ✅ AbortController + signal | ✅ 前端有 AbortController (Literature) |
| 预终止提示 | ❌ 无（Claude 主动停） | ✅ near-limit nudge（适配 DeepSeek） |

---

## 5. 工具管理

### 工具注册方式对比

```
Claude Code                           GenSci
───────────                           ──────
Tool = buildTool({                    Tool = dataclass(...)
  name: 'Bash',                       register_tool(name='shell', ...)
  description: ...,                   def shell(...)
  inputSchema: z.object(...),
  outputSchema: z.string(),
  call: async (input) => {...},
  isMcp: false,
  shouldDefer: false,
  maxResultSizeChars: 100_000,
})

Tools = Tool[]                        ALL_TOOLS: list[Tool]

isDeferredTool(tool):                 is_deferred_tool(tool):
  if tool.alwaysLoad → false            if tool.name == 'tool_search' → false
  if tool.isMcp → true                  return tool.is_deferred
  if tool.name == 'ToolSearch' → false
  return tool.shouldDefer

ToolSearchTool                        ToolSearchTool
  returns tool_reference blocks         searches ALL_TOOLS by is_deferred flag
  → API auto-injects schema             → returns schema as text
  (Anthropic 协议专有)                   (OpenAI 协议, 无 tool_reference)
```

### 工具列表

```
Claude Code 核心工具                    GenSci 核心工具
─────────────────                     ────────────────
BashTool (shell)                       shell ✅
FileReadTool                           ❌
FileWriteTool                          ❌
FileEditTool                           ❌
GlobTool                               ❌
GrepTool                               ❌
SkillTool                              skill ✅
ToolSearchTool                         tool_search ✅
AgentTool                              ❌
MCPTool (所有 MCP 工具, deferred)      MCPTool (52 工具, 不 defer)
Memory tools (read/write/delete)       memory_* ✅

GenSci 独有:
- memory_delete（Claude Code 无显式删除工具）
```

### 关键差异：MCP 工具处理

| 特性 | Claude Code | GenSci |
|------|-------------|--------|
| MCP 初始加载 | Deferred（仅名称在 system prompt） | 不 defer（完整 schema 在 function calling） |
| 发现机制 | `tool_search` → `tool_reference` → API 自动注入 | `tool_search` → 返回纯文本 schema |
| 调用方式 | LLM 直接 function calling（名称已注入） | LLM 直接 function calling（schema 已知） |
| 协议依赖 | 依赖 Anthropic API `tool_reference` | 兼容 OpenAI/Anthropic 双协议 |
| 总工具数 | 核心~10 + MCP 动态 | 6 native + 52 MCP = 58 |

---

## 6. 工具调用优先级

### Claude Code

```
LLM 响应中的 tool_use blocks 处理顺序:

1. ALL_TOOLS 数组中按名称匹配
2. 优先执行:
   - 非 deferred 工具（已经在 function calling schema 中）
   - 已发现的 deferred 工具（之前 tool_search 返回过）
3. 权限检查 (checkPermissions):
   - hook 自动允许 → 执行
   - hook 自动拒绝 → 报错
   - 无 hook → 弹交互对话框 → 用户批准/拒绝
4. 并发: 无限制（模型决定并行度）
```

### GenSci

```
LLM 响应中的 tool_calls 处理顺序:

1. ALL_TOOLS 列表按名称匹配 (next(t for t in ALL_TOOLS if t.name == name))
2. 优先执行:
   - 所有 58 工具均在同一 schema（无 defer 区分）
   - MCP 工具按 is_mcp 路由到 MCPManager.call_tool()
   - Native 工具按 fn 直接调用
3. 权限检查: ❌ 无（直接执行，无用户确认）
4. 并发: ThreadPoolExecutor(max_workers=3)
```

### 对比

| 特性 | Claude Code | GenSci |
|------|-------------|--------|
| 发现顺序 | deferred → tool_search → 注入 schema → 可调用 | 所有工具都在 schema 中，直接可调 |
| 执行路由 | all tools → name match | ALL_TOOLS → name match → is_mcp? → MCP/fn |
| 权限控制 | hook 允许/拒绝/交互对话框 | ❌ 无权限控制，直接执行 |
| 并发执行 | 无限制（模型决定） | 最多 3 个并行 |
| 超时控制 | 无硬超时（可配） | future.result(timeout=30) |
| 失败处理 | 结果返回 LLM，模型决定后续 | 结果返回 LLM，模型决定后续 |

---

## 7. Memory 管理

### 架构对比

```
Claude Code memdir                    GenSci memory
────────────────                     ──────────────
~/.claude/projects/<proj>/memory/    ~/.claude/projects/<proj>/memory/
├── MEMORY.md (入口索引)              ├── MEMORY.md (入口索引)
├── user-profile.md                   ├── <相同结构>
├── feedback-*.md
└── project-*.md

记忆类型:                             记忆类型:
  user / feedback / project /           user / feedback / project /
  reference                             reference ✅

文件格式:                             文件格式:
  Markdown + YAML frontmatter           Markdown + YAML frontmatter ✅
  ---                                  ---
  name: short-kebab-case               name: short-kebab-case
  description: ...                     description: ...
  metadata:                            metadata:
    type: user | feedback | ...          type: user | feedback | ...

关联机制:                             关联机制:
  [[memory-name]] 交叉引用              [[memory-name]] 交叉引用 ✅

加载方式:                             加载方式:
  buildMemoryPrompt() 在 query 前置     memory_read 工具按需读取
  startRelevantMemoryPrefetch()        无后台预取
  后台异步加载，不阻塞首轮
```

### 访问方式

| 特性 | Claude Code | GenSci |
|------|-------------|--------|
| 读取 | `memory_read("query")` 工具 | `memory_read(query)` 工具 ✅ |
| 写入 | `memory_write(name, content, type)` 工具 | `memory_write(name, content, type)` 工具 ✅ |
| 删除 | ❌ 无删除工具（文件系统操作） | `memory_delete(name)` 工具 |
| 预取 | ✅ `startRelevantMemoryPrefetch()` 首轮后台加载 | ❌ 无预取 |
| 入口注入 | ✅ `buildMemoryPrompt()` 自动注入前置消息 | ❌ 无自动注入 |

---

## 8. Hook 系统

### Claude Code 的 26 个事件

```
工具生命周期:
  PreToolUse       → 工具执行前 (拦截、修改、允许/拒绝)
  PostToolUse      → 工具执行后 (注入额外上下文)
  PostToolUseFailure → 工具执行失败
  PermissionRequest  → 权限请求时
  PermissionDenied   → 权限拒绝后

会话生命周期:
  SessionStart     → 新会话创建 (注入初始上下文)
  SessionEnd       → 会话结束
  Stop             → Agent 即将结束响应前
  StopFailure      → 响应因错误结束
  UserPromptSubmit → 用户提交提示词时

Agent/任务:
  SubagentStart/Stop → 子 Agent 生命周期
  TeammateIdle     → 队友空闲
  TaskCreated/Completed → 任务创建/完成

其他:
  Notification, PreCompact, PostCompact, Setup,
  ConfigChange, InstructionsLoaded,
  Elicitation/ElicitationResult,
  WorktreeCreate/Remove, CwdChanged, FileChanged
```

### GenSci 的 Hook 系统

```
server/engine/hooks.py:
  run_post_tool(name, func_info, result) → 单一 post-tool 回调

当前已注册:
  find_related_genes → 执行后自动注入 UMAP 分析指令
  (其他工具无 post-tool hooks)
```

### 对比

| 特性 | Claude Code | GenSci |
|------|-------------|--------|
| 事件数量 | 26 个 | 1 个（`run_post_tool`）|
| 钩子类型 | command/prompt/agent/http/callback/function | callback（Python 函数） |
| 并行执行 | 所有钩子并行 + 结果聚合 | 串行调用 |
| 权限控制 | PreToolUse 可拦截/允许/拒绝 | ❌ 无权限钩子 |
| 持久化 | settings.json 配置，支持 source 优先级 | 硬编码在 engine/hooks.py 中 |
| 异步支持 | ✅ async + pub/sub event system | ❌ 同步 |
| 超时控制 | ✅ 每钩子独立 timeout | ❌ 无超时 |

---

## 9. 关键流程节点提示词对比

### 系统提示词组装

```
Claude Code 系统提示词构成 (buildSystemPromptBlocks):
──────────────────────────────────────────────────
1. ATTRIBUTION_HEADER ("x-anthropic-billing-header")
2. CLI_SYSPROMPT_PREFIX ("You are Claude Code...")
3. 核心指令 (工具使用、记忆、CLAUDE.md)
4. 模型配置 (fast mode, thinking)
5. MCP 工具列表 (deferred tools 名称)
6. 技能列表 (skills/plugins)
   ──────────────────── DYNAMIC_BOUNDARY ────────────────────
7. 日期 (当前日期)
8. Git 状态
   ↑ 缓存分界: 1-6 设 cache_control: ephemeral (global),
     7-8 不缓存 (每次更新)

GenSci 系统提示词构成 (assemble_prompt):
──────────────────────────────────────────
1. STATIC_PROMPT ("You are GenSci...")
2. 日期 (Today's date)
3. 数据集路径 (real_path)
4. MEMORY_INSTRUCTIONS
5. 可用技能列表 (scan_skills() 输出)
6. Intent hints (expression/marker/summary)
7. 前轮工具结果摘要
8. "Call the tool, then explain results..."
   ↑ 无缓存分块, 无 dynamic boundary
```

### 工具使用提示词

```
Claude Code ShellTool PROMPT:            GenSci ShellTool PROMPT:
─────────────────────────────            ─────────────────────────
"Executes a command..."                  "执行 shell 命令。用于运行
                                          命令行工具..."

Claude Code SkillTool PROMPT:            GenSci SkillTool PROMPT:
──────────────────────────────           ──────────────────────────
"Execute a skill within the              与 Claude Code 基本一致
 main conversation..."
 (含 skill 发现 + 权限 + 子 agent)
```

### 记忆指令

```
Claude Code MEMORY_INSTRUCTIONS:         GenSci MEMORY_INSTRUCTIONS:
─────────────────────────────────        ────────────────────────────
"## Types of memory                     "## Memory System
 There are several discrete types..."     You have a persistent
 (xml 标签格式, <types><type><name>...)    file-based memory..."
 4 种类型各有详细描述                      Markdown + YAML frontmatter
 <scope>private/team</scope>              memory_read/write/delete
 <when_to_save><how_to_use>              无 scope（无 team mode）
 <examples>...</examples>
```

### 迭代策略指令

```
Claude Code:                             GenSci (当前):
───────────                              ──────────────
无迭代策略指令                            无迭代策略指令
（不干预 LLM 决策）                       （near-limit nudge 在 harness 层，
                                          不在提示词中）
```

---

## 10. 差距分析

### 已对齐 ✅

| 维度 | 状态 |
|------|------|
| Tool 统一注册 `list[Tool]` | ✅ `ALL_TOOLS: list[Tool]` |
| Flat 工具数组 | ✅ 不分层，统一列表 |
| `is_deferred_tool()` | ✅ `core/tool.py` 实现 |
| `build_tool()` 工厂 | ✅ `core/tool.py` 实现 |
| `register_tool()` 装饰器 | ✅ `core/tool.py` 实现 |
| MCP 工具统一路由 | ✅ `Tool.call()` → is_mcp → MCPMANAGER |
| 文件记忆 memdir | ✅ 4 类型 + MEMORY.md |
| while-true 循环 | ✅ for-range + tcl 判空 |
| maxTurns 安全边界 | ✅ max_iterations=50 |

### 未对齐 ❌

| 维度 | Claude Code | GenSci | 优先级 |
|------|-------------|--------|--------|
| Token budget | 有 diminishing returns 检测 | 无 | P2 |
| 消息压缩 | snip→microcompact→autocompact | 无 | P2 |
| 错误恢复 | prompt_too_long/oom 多层 | 仅 retry | P2 |
| 权限系统 | hook + 交互式批准/拒绝 | 无 | P1 |
| MCP 沙箱 | 有 sandbox 隔离 | 无 | P2 |
| API 重试 (streaming) | 有 (模型降级) | 无 (断连即结束) | P1 |
| Hook 系统 | 26 事件 + 4 类型 | 1 个 post_tool | P3 |
| Memory 预取 | 后台异步加载 | 无 | P2 |
| 模型降级 | 自动降级到 fallback model | 无 | P2 |
| Tool 文件持久化 | maxResultSizeChars + 磁盘备份 | 50000 字符硬截断 | P3 |
| 子 Agent | AgentTool + forkSubagent | 无 | P3 |
| 话题分支/恢复 | 全消息链快照 | 线性 | P3 |

### P1（短期优先）

1. **Streaming 路径 API 重试** — 给 `_stream_sse()` 加 transient 错误重试
2. **基本权限控制** — shell/skill 工具执行前至少加一次用户确认

### P2（中期）

3. **消息压缩** — 长对话时自动摘要历史消息
4. **Memory 预取** — 对话开始时异步加载记忆
5. **模型降级** — DeepSeek 失败时自动切 Ollama
6. **Token budget** — 按轮次 token 消耗递减自动停止

### P3（长期）

7. **Hook 系统扩展** — PreToolUse / PostToolUse / Stop 事件
8. **子 Agent 支持** — LLM 可 spawn 子 Agent 并行处理
9. **话题分支** — 从任意历史节点恢复对话
10. **Tool 结果磁盘持久化** — 大结果自动存文件
