# AI Agent 八大主流架构详解 & GenSci 架构分析

> 本文档对 2026 年业界主流的 8 种 AI Agent 架构进行逐一介绍，并深入分析 GenSci V4 当前采用的混合架构，包括其实现状况、缺失组件和发展方向。

---

## 一、八大架构总览

### 1. ReAct · 推理与行动协同

**核心思想：** Thought → Action → Observation 循环。LLM 每步先推理（思考要做什么），再行动（调工具/写代码），再观察结果，继续下一轮推理。

**代表项目：** OpenAI Function Calling、Claude Tool Use、ReAct (Yao et al., ICLR 2023)

**优点：** 最简单通用，几乎所有场景都能套用。易于调试和实现。

**缺点：** 需要反复调大模型，成本高且速度慢。串行执行，每一步等上一步完成。

**适用场景：** 简单工具调用、单步问答、快速原型。

---

### 2. Plan-and-Execute · 规划与执行分离

**核心思想：** 将任务拆为两个阶段。规划器（Planner）将复杂目标分解为有序子任务，执行器（Executor）按计划逐个执行，遇问题可回退重试。

**代表项目：** BabyAGI、Plan-and-Solve (Wang et al., ACL 2023)、SWE-agent

**优点：** 非常适合多步推理的复杂任务，具备可回滚能力。执行器可用更便宜的模型。

**缺点：** 规划质量取决于 LLM，规划结果不一定准确。计划可能在执行过程中过时。对简单任务过于笨重。

**适用场景：** 多步代码变更、复杂研究、结构化报告生成。

---

### 3. Multi-Agent · 多智能体协作

**核心思想：** 多个专业 Agent 协作。协调器（Orchestrator）负责任务分发，专家 Agent（搜索、写作、编程、质检）各司其职，共享知识库并汇总结果。

**代表项目：** AutoGen (Microsoft)、CrewAI、ChatDev、OpenAI Agents SDK

**优点：** 专业分工明确，每个 Agent prompt 极小，可并行执行，像真实团队运作。

**缺点：** 协调成本高，Agent 间可能冲突或沟通不畅。Token 消耗约 5x 单 Agent。

**适用场景：** 跨职能工作流、大规模研究、需要多领域专家配合的任务。

---

### 4. Reflective Agent · 反思型智能体

**核心思想：** 在生成初稿后，进入"生成→反思→找错→修改→再检查"的循环，通常迭代 3-5 轮，直到输出质量达标才返回。

**代表项目：** Reflexion (Shinn et al., NeurIPS 2023)、Generator-Critic 模式、Self-Critique

**优点：** 输出质量极高，具备自我进化能力。HumanEval pass@1 可达 91%。

**缺点：** 成本高昂，每轮迭代都调大模型（约 2x Token 成本）。需要有可验证的评估标准。

**适用场景：** 代码生成、法律/合规文档、内容创作等质量敏感场景。

---

### 5. Tool-Augmented · 工具增强型

**核心思想：** 给大模型装上手和脚。Agent 维护一个工具列表（搜索、数据分析、发邮件等），自主决定调哪个工具，将结果整合后回复。

**代表项目：** MCP Protocol (Anthropic)、OpenAI Function Calling、各种 Plugin 系统

**优点：** 让 Agent 从"嘴炮"变为"实干家"，能够执行实际业务操作。成本低、速度快、可靠性高。

**缺点：** 工具本身的质量和 Schema 定义直接决定 Agent 的能力上限。需要持续维护工具集。

**适用场景：** 连接 CRM/Slack/数据库等外部系统、自动化已知流程。

---

### 6. Memory-Augmented · 记忆增强型

**核心思想：** 构建四级记忆体系：当前会话上下文 → 短期记忆 → 长期记忆（向量数据库）→ 知识库。使 Agent 在多轮、长期交互中不会"失忆"。

**代表项目：** Mem0 (mem0.ai)、LangGraph + Store、MemGPT/Letta、Zep

**优点：** 适合需持续交互和个性化服务的场景。可积累领域知识。

**缺点：** 记忆管理复杂，存储量随时间增长。记忆提取质量直接影响效果。有记忆冲突/过时风险。

**适用场景：** 长期对话、个性化助手、知识密集型任务。

---

### 7. RAG Agent · 检索增强生成

**核心思想：** "先查资料再回答"。流程为：接收查询 → 向量化 → 检索知识库 → 排序取最优结果 → 拼入上下文 → 由 LLM 生成最终答案。与传统 RAG 的区别在于 Agent 可**主动决定**何时检索、如何改写查询、是否过滤结果。

**代表项目：** Self-RAG、Corrective RAG、HyDE、Agentic RAG

**优点：** 有效减少模型幻觉，回答可溯源，知识库可实时更新。多轮检索可处理复杂查询。

**缺点：** 检索质量直接决定回答质量，需要持续维护知识库。每轮检索增加延迟。

**适用场景：** 客服系统、文档问答、研究文献综述。

---

### 8. Autonomous Loop · 自主智能体循环

**核心思想：** 自动化程度最高的架构。设一个目标后，Agent 自动进入"拆解任务→排优先级→执行→评估→记录→追踪进度→拿下个任务"的无限循环，直到目标达成。**没有人在回路里。**

**代表项目：** Devin (Cognition AI)、Manus、AutoGPT、BabyAGI

**本质区别：**

| 对比维度 | 其他 7 种架构 | Autonomous Loop |
|---------|-------------|-----------------|
| 触发方式 | 用户一条指令，Agent 执行一次 | 用户设目标，Agent 自主跑完全程 |
| 执行模式 | 线性执行，一次到底 | 闭环执行：拆解→执行→评估→再拆解→... |
| 状态管理 | 靠消息数组维持上下文 | 有任务队列、进度追踪、评估标准、日志系统 |
| 容错机制 | 出错就报给用户 | 自动重试、回退、换方案 |
| 对模型要求 | GPT-4o-mini 也能跑 | 需要强自我评估和长期规划能力 |

**优点：** 高度自主，设置后可放手不管。适合长期运行的任务。

**缺点：** 对模型推理能力和系统稳定性要求极高。存在失控风险。需额外的安全护栏。

**适用场景：** 长期研究项目、自动化报告生成、持续监控与分析。

---

## 二、GenSci V4 架构分析

### 采用的架构：ReAct + Memory-Augmented 混合

GenSci V4 不是纯某一种架构，而是结合了 2 种模式的混合体：

```
用户输入
    ↓
Intent Classifier (10 种意图, 规则+TF-IDF)
    ↓
Skill Retriever (22 工具 → Top-7, TF-IDF)
    ↓
Dynamic Prompt (从 67KB 降到 13KB)
    ↓
LLM Orchestrator (ReAct 循环, max 5 轮)
    ↙              ↘
Tool Executor    Layered Memory
(并行 ThreadPool) (3 层 SQLite)
    ↘              ↙
  结果整合 → SSE 流式输出
```

| 组件 | 属于哪种架构 | 实现方式 |
|------|-------------|---------|
| ReAct 循环 | **ReAct** | Tool-calling loop，max 5 轮迭代 |
| Intent 分类 | **ReAct** 的前处理 | 规则 + TF-IDF，10 种意图 |
| Skill 检索 | **ReAct** 的优化 | TF-IDF，22→Top-7，减少 Prompt 体积 |
| 并行工具执行 | **ReAct** 的优化 | ThreadPoolExecutor |
| 3 层记忆 | **Memory-Augmented** | SQLite：Procedural + Working + Entity |
| 零成本实体提取 | **Memory-Augmented** 的优化 | 从 tool_call 参数提取，不用 LLM |
| SSE 流式 | 工程优化 | 6 种事件类型 |

### Planner 有吗？

**没有独立的 Planner 组件。**

当前任务的"拆解"靠两种方式：

1. **System Prompt 提示**（LITERATURE_SYSTEM_PROMPT）：
   > "如果用户的提问涉及多个子问题…识别出 2-3 个独立的搜索方向，在同一个 LLM 响应中同时调用 web_search 多次"

2. **LLM 自主决定**：模型在单次响应中输出多个 tool_calls，框架并发执行

问题在于：
- 这种方式**不保证** LLM 一定会拆解——取决于模型本身的意愿和能力
- 拆解结果**不可结构化**——没有任务列表、优先级、依赖关系
- 没有**进度追踪**——不知道做到哪一步了

### 怎么拆解任务？

当前方式（不够好）：

```
用户: "IPF有哪些研究，可下载的公共数据有哪些，共同点是什么？"

→ LLM 可能同时输出 3 个 web_search 调用（靠 system prompt 引导）
→ 框架并行执行（ThreadPool）
→ LLM 综合结果

但可能发生的坏情况：
→ LLM 只输出 1 个 web_search（没拆解）
→ 或者输出了但方向不对（搜了同样的关键词）
→ 或者需要多步迭代（先搜再分析），但并行执行不支持依赖
```

理想方式（欠缺）：

```
→ 独立 Planner 生成任务列表：
    1. search-ipf-studies   优先级: 高, 依赖: 无
    2. search-ipf-data      优先级: 高, 依赖: 无
    3. compare-findings     优先级: 中, 依赖: [1, 2]
→ 任务队列调度
→ 逐组执行
→ 评估结果是否够用，不够则追加搜索
```

### 怎么匹配工具？

当前方式（已有，相对完善）：

```
用户输入
    ↓
Intent Classifier (10 意图, TF-IDF, 零 LLM 成本)
  命中 'marker' → intent = 'marker'
    ↓
Skill Retriever (TF-IDF, 22 工具的 description + SKILL.md)
  计算 cosine similarity → 取 Top-7
  intent 命中 'marker' → find_marker_genes 得分 ×1.5 boost
    ↓
只把 Top-7 工具的 schema 放进 prompt (13KB)
  （vs V3 全部 22 工具进 prompt = 67KB）
    ↓
LLM 从中选择调用的工具
```

匹配链路是完整的：**用户意图 → 分类 → 检索 → 筛选 → LLM 选择**。

### 链路完善吗？

**不完善，缺 3 块核心能力：**

| 缺失组件 | 具体问题 | 影响 |
|---------|---------|------|
| **Planner** | 没有独立规划器 | 多步任务可能遗漏子问题，无法处理依赖关系 |
| **Evaluator** | 没有结果质量评估 | LLM 说"好了"就是好了，无法验证 |
| **Monitor** | 没有指标采集 | 不知道每次请求的延迟、Token 消耗、成功率 |

**当前链路的完成度：~65%**

```
第一阶段（已有）: Intent → Retriever → Prompt → LLM → Tool → Memory
                    ✅       ✅         ✅      ✅    ✅     ✅

第二阶段（缺失）:        Planner → Queue → Execute → Evaluate → Record
                           ❌       ❌      ⚠️部分      ❌        ❌

第三阶段（缺失）:        Monitor → Alert → Iterate
                           ❌       ❌      ❌
```

### 架构类型归属

| 8 大架构 | GenSci 有吗 | 程度 |
|----------|------------|------|
| ReAct | ✅ 核心 | Loop 完整，Intent+Retriever 优化了 Prompt |
| Plan-and-Execute | ⚠️ 部分 | 靠 system prompt 提示，无独立 Planner |
| Multi-Agent | ❌ | 单 Agent，无子 Agent 协作 |
| Reflective | ❌ | 没有自我批评/修正环节 |
| Tool-Augmented | ✅ 完整 | 22 工具，MCP/FC 兼容 |
| Memory-Augmented | ✅ 完整 | 3 层 SQLite，零成本实体提取 |
| RAG Agent | ⚠️ 部分 | 通过 web_search 实现，但无专用索引 |
| Autonomous Loop | ❌ | 每次都要用户触发，不会自主推进 |

---

## 三、下一步建议

### 短期可补（2-3 天）

| 模块 | 工作量 | 做法 |
|------|--------|------|
| **Planner** | 1-2 天 | 用廉模型（DeepSeek-Tiny）做任务拆解，输出结构化列表 `[{id, desc, deps, priority}]` |
| **Evaluator** | 1 天 | 对搜索结果自问"这些够回答吗？"，不够则追加 |
| **Monitor** | 0.5 天 | SQLite log 表：耗时、Token、工具调用数 |

### 长期可做

| 方向 | 说明 |
|------|------|
| **Plan + ReAct 混合** | Planner 出大方向 → ReAct 执行细节，结合两者优势 |
| **Memory 向量化** | 用 embedding 做语义检索替代 TF-IDF 关键词 |
| **Agentic RAG** | 对内部文档建立知识库索引，支持自然语言检索 |
| **可观测性** | OpenTelemetry + 评估仪表盘 |

---

**对应 SVG 图：** `docs/svg/gensci_architecture.svg`
