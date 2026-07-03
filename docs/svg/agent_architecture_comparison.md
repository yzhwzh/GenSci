# Agent Architecture Comparison Table

| # | Architecture | Pipeline | Representatives | Pros | Cons | Best For |
|---|-------------|----------|----------------|------|------|----------|
| 1 | **ReAct / Function Calling** | User → LLM → Tool → LLM → Tool → ... → Output | OpenAI Function Calling, Claude Tool Use, ReAct (Yao et al.) | • Simplest to implement<br>• Easy to debug<br>• Minimal infra needed | • Serial execution (slow)<br>• All tools in context (bloated prompt)<br>• No persistent memory | Quick prototypes, single-step tools, LLM-native apps |
| 2 | **Plan-then-Execute** | User → Planner → [Sub-task 1 → Sub-task 2 → Sub-task 3] → Aggregator → Output | BabyAGI, HuggingGPT, MetaGPT, Plan-and-Solve | • Handles complex multi-step tasks<br>• Clear task trace<br>• Supports conditional branching | • Plan quality depends on LLM<br>• High token cost (multiple LLM calls)<br>• Rigid — hard to replan mid-execution | Research synthesis, multi-step analysis, pipeline workflows |
| 3 | **Memory-Augmented** | User → Memory Recall → LLM → Tool → Memory Store → LLM → Output | Mem0 (mem0.ai), LangGraph + Store, RAG Agent, MemGPT/Letta | • Cross-session memory<br>• Domain knowledge accumulation<br>• Personalized user experience | • Memory quality is critical<br>• Extra infrastructure needed<br>• Risk of stale/conflicting facts | Long-running conversations, personalized assistants, knowledge-intensive tasks |
| 4 | **Multi-Agent Collaboration** | User → Orchestrator → [Search, Analysis, Viz, Review Agents] → Output | AutoGen (Microsoft), CrewAI, ChatDev, Orchestrator Pattern | • Each agent has small focused prompt<br>• Highly modular & specialized<br>• Agents can run in parallel | • Coordination overhead<br>• High latency (multi-LLM round-trips)<br>• Complex error handling | Enterprise workflows, complex pipelines with distinct roles |
| 5 | **GenSci V4 (Hybrid)** | User → Intent → Retriever → Dynamic Prompt → LLM → Tool (parallel) → Memory → Output | GenSci single-cell platform | • Intent+Retriever cuts prompt 80% (67KB→13KB)<br>• Parallel tools give 2-3x speedup<br>• 3-layer SQLite memory, cross-session<br>• Zero-cost entity extraction (no LLM) | • No explicit Planner yet<br>• No evaluation harness<br>• No monitoring/metrics | Domain-specific tools (bioinformatics), real-time streaming, resource-constrained environments |

## Key Design Decisions Comparison

| Dimension | ReAct | Plan-then-Execute | Memory-Augmented | Multi-Agent | GenSci V4 |
|-----------|-------|-------------------|------------------|-------------|-----------|
| **Tool Selection** | All tools in context | Per sub-task | Via memory context | Per sub-agent | Intent → Retriever → Top-7 |
| **Tool Execution** | Serial | Serial per task | Serial | Parallel possible | **Parallel (ThreadPool)** |
| **Memory** | None (context only) | Sub-task context | **Persistent (SQL/Vector)** | Per-agent context | **3-layer (Procedural+Working+Entity)** |
| **Planning** | Implicit (LLM decides) | **Explicit (Planner LLM)** | Implicit | Orchestrator decides | Implicit (system prompt guided) |
| **Prompt Size** | Full tool list | Per sub-task | Memory + tools | Agent-specific | **Dynamic, 80% smaller** |
| **Latency** | High (serial) | Very high (multi-LLM) | Medium | Very high (multi-agent) | **Low-Medium (parallel)** |
| **Complexity** | Low | Medium | Medium-High | **High** | Medium |

## Architecture Selection Guide

```
Simple task, one-shot query
    → ReAct / Function Calling

Multi-step, needs planning
    → Plan-then-Execute

Long conversation, needs memory
    → Memory-Augmented

Different roles, complex pipeline
    → Multi-Agent

Domain-specific tools, need speed
    → GenSci-style Hybrid
```
