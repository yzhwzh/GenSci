# GenSci Agent 结构化记忆系统

> Why structured memory? Mainstream layered approaches & GenSci's adopted design.
> Updated: 2026-07-02

---

## 一、为什么需要结构化记忆

### 问题：Agent 天然是"失忆"的

LLM 每次请求是独立的，没有内置的"记住上次做了什么"的能力。在 GenSci 的场景中，这导致：

```
用户: "分析 ACE2 在肺部的表达"
  → Agent 调 web_search 查了 3 个数据库，返回结果
  → Agent 生成 boxplot，展示 ACE2 在 Control/IPF 中的表达差异

用户: "跟 TMPRSS2 比较"
  → Agent 忘了 ACE2 的结果，需要重新搜索
  → ❌ 重复查询、用户体验割裂
```

### 非结构化记忆的瓶颈

最早的方案是把所有对话历史塞进系统提示词（system prompt）：

```
# V3 的方案（非结构化）
system_prompt = STATIC_PROMPT + ALL_SKILL_DOCS(22个) + ALL_CONVERSATION_HISTORY
→ ~67KB 的 prompt → 成本高、LLM 注意力分散、关键信息被淹没
```

三个核心问题：

| 问题 | 后果 |
|------|------|
| **信息过载** | 所有技能文档 + 全部历史 → 上下文膨胀，LLM 注意力稀释 |
| **无结构检索** | 无法精准定位"用户上次分析的基因是 ACE2"，只能全文扫 |
| **无时效衰减** | 一周前的查询和 1 分钟前的查询有相同权重 |

### 结构化记忆的三大价值

1. **精准召回**：通过 entity type + relation 索引，直接回答"用户看过哪些基因"
2. **零额外成本**：实体从 tool_call 参数和返回值直接提取，不需要额外 LLM 调用
3. **分层降级**：从对话上下文 → 工作记忆 → 实体层逐层回溯，减少无效检索

---

## 二、工业界主流分层方案

### 方案一：Mem0（最广泛采用）

Mem0（GitHub 3k+ stars）是生产环境用得最多的 agent memory 方案，被 AutoGen、CrewAI、Dify 等框架集成。

```
┌──────────────────────────────────────────────┐
│                  Mem0                        │
├──────────────────────────────────────────────┤
│  User Memory Layer     ← 用户偏好（显式+隐式） │
│    • favorite_genes=["ACE2", "TMPRSS2"]      │
│    • preferred_plots=["boxplot"]             │
├──────────────────────────────────────────────┤
│  Session Memory Layer  ← 当前会话事实         │
│    • current_gene="ACE2"                     │
│    • current_disease="IPF"                   │
├──────────────────────────────────────────────┤
│  Entity Memory Layer   ← 实体知识图谱         │
│    • [ACE2] → [expressed_in] → [Alveolar]   │
├──────────────────────────────────────────────┤
│  Semantic Memory Layer ← 向量库 (faiss)       │
│    • embed(tool_call 结果) → 语义检索         │
└──────────────────────────────────────────────┘
```

**核心能力**：
- 结构化实体提取（从对话中抽取出基因、疾病等实体和关系）
- 重要性打分 + 时间衰减的加权召回算法
- 跨 session 的长期记忆共享

### 方案二：LangGraph Store（线程隔离模式）

LangGraph 用 `thread_id` 做 session 隔离

```
MemoryStore (Namespace 隔离)
├── thread: "literature-lung_IPF"     ← 文献 Agent
│   └── facts: [
│       "GSE12345 (IPF scRNA-seq)",
│       "已建议用户发邮件请求新数据"
│   ]
└── thread: "path/to/dataset.h5ad"    ← 分析 Agent
    └── facts: [
        "用户为 ACE2 做了 boxplot",
        "对比 Control vs IPF 组"
    ]
```

**核心能力**：Namespace 粒度隔离 + Store 统一接口（可切换 SQLite/Postgres/Redis）

### 方案三：自建分层

大多数中小项目的自建方案，也是 GenSci 当前采用的 —— 在 SQLite 上构建分层，不做向量检索，覆盖 80% 场景。

---

## 三、GenSci 的分层设计 (LayeredMemory)

### 架构总览

```
                    ┌─────────────────────┐
                    │  用户输入 (query)     │
                    └────────┬────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────┐
│  Layer 3: Procedural Memory (只读)               │
│  ├─ SkillRetriever (TF-IDF keyword index)       │
│  ├─ 22 SKILL.md + 函数定义                       │
│  └─ 不随对话变化                                 │
└────────────────────┬────────────────────────────┘
                     │ 命中技能 → 直接注入 prompt
                     ▼
┌─────────────────────────────────────────────────┐
│  Layer 2: Working Memory (读写)                   │
│  ├─ AgentMemory (SQLite, facts 表)               │
│  ├─ 从用户消息提取: intent, gene, celltype         │
│  └─ 按 session_id 隔离                           │
└────────────────────┬────────────────────────────┘
                     │ 未命中 → 查实体层
                     ▼
┌─────────────────────────────────────────────────┐
│  Layer 1: Entity Memory (读写) ★ NEW             │
│  ├─ EntityMemory (SQLite, entities 表)           │
│  ├─ 从 tool_call 参数直接提取 (零 LLM 开销)       │
│  ├─ 结构化字段: entity_type, relation, target     │
│  └─ 支持按类型/名称/关系精准查询                   │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│  Scored Recall (排序合并)                         │
│  ├─ 时效性 0-0.5                                 │
│  ├─ 重要性 0-0.3                                 │
│  ├─ 访问频率 0-0.1                               │
│  ├─ 查询相关度 0-0.4                             │
│  └─ 返回 Top-5 注入 system prompt                 │
└─────────────────────────────────────────────────┘
```

### 文件结构

```
server/agent/memory/
├── __init__.py       ← LayeredMemory + 向后兼容导出
├── working.py        ← AgentMemory (原有工作记忆)
├── entities.py       ← EntityMemory + extract_from_tool (新增实体层)
└── layered.py        ← LayeredMemory (三层组合 + 打分排序)
```

### 三个存储层

#### Layer 3: Procedural Memory（技能层）

由 `SkillRetriever` 管理，TF-IDF 倒排索引。

```python
retriever = SkillRetriever()
retriever.build_index(SKILL_REGISTRY)
relevant_skills = retriever.retrieve("show ACE2 expression", top_n=7)
```

#### Layer 2: Working Memory（事实层）

从用户消息中提取意图、基因、细胞类型。向后兼容 V3。

```python
memory.store_fact(session_id, {"intent": "expression", "gene": "ACE2"})
facts = memory.recall(session_id, gene="ACE2")
```

#### Layer 1: Entity Memory（实体层）★ NEW

**核心创新：从 tool_call 参数直接提取实体，零额外 LLM 成本。**

```python
def extract_from_tool(name, args, result):
    if name == 'expression_plot':
        return [{
            'entity_type': 'gene',
            'entity_name': 'ACE2',
            'relation': 'expression_plotted',
            'context': '基因 ACE2 的表达图已生成',
        }]
    if name == 'web_search':
        return [{
            'entity_type': 'disease',
            'entity_name': 'IPF',
            'relation': 'literature_searched',
            'context': '搜索了 IPF 相关文献',
        }]
```

**支持的 9 种实体类型**：

| 类型 | 示例 | 来源工具 |
|------|------|---------|
| `gene` | ACE2, TMPRSS2 | expression_plot, gene_info, find_related_genes |
| `disease` | IPF, COPD | web_search |
| `celltype` | Alveolar Type2 | find_marker_genes, gene_expression |
| `comparison` | Control_vs_IPF | differential_expression |
| `method` | MannWhitney, cellphonedb | statistical_analysis, cell_communication |
| `pathway_db` | GO, KEGG | pathway_enrichment |
| `meta` | Group, Condition | expression_plot |
| `search` | literature:IPF | web_search |
| `export` | CSV | export_tables |

### 召回算法

```python
def _score_and_rank(self, items, query):
    for item in items:
        score = 0.0
        hours_ago = (now - item.timestamp) / 3600
        score += max(0, 0.5 - hours_ago * 0.01)     # 时效
        score += min(0.3, importance * 0.06)         # 重要性
        score += min(0.1, access_count * 0.02)       # 访问频率
        if query_upper in entity_name:
            score += 0.15                            # 查询相关
        if 'gene' in entity_type: score += 0.1       # 类型加成
    return sorted(items, key=score, reverse=True)[:5]
```

### Session 隔离

| Agent | Session ID | 存储内容 |
|-------|-----------|---------|
| 分析 (process_chat) | `real_path` (数据集路径) | 基因分析、统计检验、可视化 |
| 文献 (literature) | `literature-{context}` | 文献搜索、疾病/基因发现 |
| 流式分析 (streaming) | `real_path` | 同 process_chat |

两条 session namespace 完全隔离，互不干扰。

---

## 四、与 V3 的对比

| 维度 | V3 (旧) | V4 (新) |
|------|---------|---------|
| 记忆层数 | 单层 (AgentMemory) | 3 层 (Procedural + Working + Entity) |
| 实体提取 | 从 messages 提取 (需 LLM) | 从 tool_call args 提取 (零成本) |
| 实体类型 | 仅 gene, celltype | 9 种类型 |
| 召回排序 | ORDER BY timestamp DESC | 5 维打分 |
| 精确查询 | 不支持 | 按 entity_type 精准过滤 |
| 导入方式 | `from agent.memory import AgentMemory` | 向后兼容 + `LayeredMemory` |
| 存储后端 | SQLite (facts 表) | SQLite (facts + entities 两张表) |

### 价值验证

```
场景: 用户说 "再看一下 ACE2 的表达"

V3: 扫描 messages → JSON parse → 匹配 → 返回 ≈ 5ms
V4: 查询 entities WHERE entity_type='gene' AND entity_name='ACE2'
    → 直接命中 → 返回上下文
    + 同时 recall 搜索中的 IPF 相关文献
    → 合并排序 → Top-5  ≈ 2ms
```

---

## 五、设计取舍

| 方案 | Mem0 | LangGraph | GenSci |
|------|------|-----------|--------|
| 结构化实体提取 | ✓ | (由开发者实现) | ✓ **从 tool_call 提取** |
| 实体图谱层 | ✓ | ✓ | ✓ **SQLite entities 表** |
| 时间衰减打分 | ✓ | ✓ | ✓ **5 维打分** |
| Session 隔离 | namespaces | thread_id | ✓ **session_id 模式** |
| 向量语义检索 | ✓ (faiss) | (外部集成) | ✗ **TF-IDF 够用** |
| 跨 session 共享 | ✓ | ✓ | ✗ **不需要** |
| 外部依赖 | faiss, openai | langchain-core | ✗ **零新增依赖** |

### 后续可做

1. **记忆可视化**：在 Tissue Workspace 增加 /mem 命令显示 entities 图谱
2. **事实合并**：entity 超过阈值时用 LLM 做轻量摘要
3. **前端接入**：在 ChatPanel 展示 "Agent 记住了哪些信息" 折叠面板

---

## 六、开发指南

### 添加新的实体提取规则

```python
# server/agent/memory/entities.py
def _extract_my_tool(args, result):
    entities = []
    if args.get('my_param'):
        entities.append({
            'entity_type': 'custom_type',
            'entity_name': args['my_param'],
            'relation': 'custom_action',
            'context': f'执行了: {args["my_param"]}',
        })
    return entities

# 在 extract_from_tool 的 extractors dict 中注册
extractors: dict[str, callable] = {
    ...
    'my_tool': _extract_my_tool,
}
```

### 清理记忆

```python
memory.clear_session(session_id)              # 清除所有层
memory.working.clear_session(session_id)       # 仅清除工作记忆
memory.entities.clear_session(session_id)      # 仅清除实体层
```
