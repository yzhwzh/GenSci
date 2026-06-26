# GenSci V4 — Agent Architecture 开发文档

> 基于 Claude Code agent-development 标准 + skill-creator 规范构建
> 开发日期：2026-06-26

---

## 一、架构总览

```mermaid
graph TB
    User[用户输入] --> Intent[Intent Classifier<br/>意图分类器]
    
    subgraph Pipeline [核心 Pipeline]
        Intent --> Retriever[Skill Retriever<br/>技能检索器]
        Intent --> Planner[Task Planner<br/>任务规划器]
        Retriever --> Prompt[Dynamic Prompt<br/>动态提示组装]
        Planner --> Prompt
        Prompt --> LLM[LLM Orchestrator<br/>大模型编排器]
        LLM --> Tools[Skill Executor<br/>22 个技能函数]
        Tools --> LLM
        LLM --> Memory[Memory Manager<br/>记忆管理器]
    end
    
    Memory --> SQLite[(SQLite<br/>长期记忆)]
    SQLite --> Prompt
```

---

## 二、核心流程

### 单步查询

```mermaid
sequenceDiagram
    participant User as 用户
    participant FE as 前端
    participant Intent as 意图分类器
    component Retrieve as 技能检索
    component Prompt as 提示组装
    component LLM as DeepSeek
    component Tool as 技能函数
    
    User->>FE: "展示ACE2的表达比例"
    FE->>Intent: 发送请求
    Intent->>Intent: 关键词匹配 → expression
    FE->>Retrieve: 检索 Top-7 技能
    FE->>Prompt: 组装 ~13KB 提示词
    FE->>LLM: 请求
    LLM->>Tool: get_gene_expression(ACE2)
    Tool-->>LLM: 结果
    LLM-->>FE: 回复
    FE-->>User: 显示
```

### 多步查询

```mermaid
sequenceDiagram
    participant Planner as 任务规划器
    participant LLM as DeepSeek
    participant Tools as 技能
    
    User->>Planner: "展示ACE2表达，再找相关基因"
    Planner->>Planner: 按"then"拆解 → 2个子任务
    Note over Planner,Tools: 任务1: expression(ACE2)
    LLM->>Tools: get_gene_expression(ACE2)
    Note over Planner,Tools: 任务2: related_genes(ACE2) [依赖1]
    LLM->>Tools: find_related_genes(ACE2)
    LLM-->>User: 综合回复
```

---

## 三、组件详解

### 3.1 Intent Classifier

**文件**: `server/agent/intent.py`
**测试**: 12/12 ✅
**意图类型**:

| 意图 | 触发关键词 | 对应工具 |
|------|-----------|---------|
| `summary` | summarize, 数据概览 | get_data_summary |
| `expression` | expression, 表达, per sample | get_gene_expression, expression_plot |
| `marker` | marker gene, top gene | find_marker_genes |
| `deg` | deg, 差异表达 | differential_expression |
| `related_genes` | co-expressed, 共表达 | find_related_genes |
| `pathway` | enrichment, pathway, 富集 | pathway_enrichment |
| `communication` | cell communication, cellphonedb | cell_communication |
| `trajectory` | trajectory, pseudotime, paga | trajectory_inference |
| `annotation` | annotate, 注释 | gene_annotation |
| `perturbation` | knockout, 扰动 | perturbation_analysis |
| `regulatory_network` | scenic, grn | gene_regulatory_network |
| `subcluster` | subcluster, 亚群 | subcluster_annotation |

### 3.2 Skill Retriever

**文件**: `server/agent/retriever.py`
**测试**: 7/7 ✅
**算法**: TF-IDF 余弦相似度 + Intent Boost (1.5x)
**改进**: V3 暴露 22 个工具 → V4 仅暴露 Top-7

### 3.3 Dynamic Prompt Assembler

**文件**: `server/agent/prompt.py`
**测试**: 6/6 ✅
**效果**: 67KB → ~13KB（↓80%）

### 3.4 Task Planner

**文件**: `server/agent/planner.py`
**测试**: 5/5 ✅
**规则**: 按 `then`, `after that`, `next` 分割

### 3.5 Memory Manager

**文件**: `server/agent/memory.py`
**测试**: 6/6 ✅
**存储**: SQLite (`facts` 表)
**内容**: session_id, timestamp, fact_data (JSON)

---

## 四、与 V3 对比

| 维度 | V3（旧） | V4（新） |
|------|---------|---------|
| 架构 | 简单 LLM + Tool Calling | 完整 Agent Pipeline |
| 意图识别 | 无 | 12 种分类器 |
| 技能匹配 | 全部 22 个暴露 | 仅 Top-7 相关 |
| Prompt 大小 | 67KB 全量注入 | ~13KB 动态组装 |
| 长期记忆 | 无 | SQLite 持久化 |
| Summary 拦截 | system prompt 建议 | 服务端硬拦截 |
| 测试覆盖 | 4 前端测试 | 4 前端 + 36 后端测试 |
| API 兼容性 | — | 与 V3 完全兼容 |

---

## 五、项目结构

```
server/
├── agent/                          # Agent 引擎（新增）
│   ├── __init__.py                 # 编排器
│   ├── intent.py                   # 意图分类器
│   ├── retriever.py                # TF-IDF 检索
│   ├── prompt.py                   # 动态提示组装
│   ├── memory.py                   # SQLite 记忆
│   ├── planner.py                  # 任务规划
│   └── tests/                      # 36 个测试
├── llm_proxy.py                    # 薄封装 → 委托给 agent/
├── routes.py                       # API 路由（不变）
└── skills/                         # 23 个技能（增强）
    ├── __init__.py                 # + 资源发现
    └── get_gene_expression/
        ├── __init__.py
        └── SKILL.md                # + 参数映射表
```

---

## 六、运行

```bash
python3 server/main.py --port 6000        # 启动后端
npm test                                   # 前端测试 4/4
for t in server/agent/tests/*.py; do python3 "$t"; done  # 后端测试 36/36
npx tsc --noEmit                           # 类型检查
```
