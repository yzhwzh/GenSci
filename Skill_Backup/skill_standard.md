# GenSci Skill 开发标准

> 本系统遵循 **Claude Code Skill-Creator 标准**（`~/.claude/plugins/marketplaces/.../skill-creator/`）。
> OmicOS / OmicClaw 的 SKILL.md 格式与此一致。

## 一、架构

每个 skill = 一个文件夹，自动发现，即建即用：

```
server/skills/
├── __init__.py       ← 注册表 + 自动发现（勿改）
├── _base.py          ← 公共辅助函数（勿改）
└── my_skill/         ← skill 名 = 文件夹名
    ├── __init__.py   ← (可选) @register_skill 注册 Python 函数 = Tool
    ├── SKILL.md      ← LLM 参考文档（YAML frontmatter + Markdown）
    ├── scripts/      ← (可选) 辅助脚本（shell/Python）
    ├── references/   ← (可选) 详细参考文档，按需加载
    └── assets/       ← (可选) 模板、图标等输出资源
```

### 两种 skill 类型

| 类型 | 有 `__init__.py` | 有 `SKILL.md` | 前端显示 |
|------|-----------------|---------------|---------|
| **Tool Skill** | ✅ 注册 `@register_skill` | ✅ 有 | "🔧 tool" 标签，LLM 可直接调用 |
| **Reference Skill** | ❌ 无 | ✅ 有 | "📄 reference" 标签，仅 LLM 参考 |

---

## 二、SKILL.md 格式（遵循 skill-creator 标准）

```yaml
---
name: my_skill                # 必填，小写+下划线，全局唯一
description: "一句话描述。LLM 靠它决定是否调用，务必写清楚何时用、怎么用。"
title: "My Skill Display Name"  # 可选，前端显示
---

# My Skill

## Overview

简短概述。Tool Skill 说明参数组合用法，
Reference Skill 说明大模型需要参考的内容。

## Parameters（Tool Skill 必填）

| 参数 | 必填 | 值 | 说明 |
|------|------|-----|------|
| `gene` | 是 | string | 基因名 |
| `group_by` | 否 | `CellType` / `both` / `sample_celltype` | 分组方式 |

## Common Query → Parameter Mapping（Tool Skill 必填）

| 用户说 | 参数 |
|--------|------|
| "Show ACE2 expression by cell type" | `gene=ACE2, group_by=CellType` |
| "Per sample per cell type grouped by Group" | `gene=ACE2, group_by=sample_celltype` |

## Output（可选）

描述返回的 JSON 结构。
```

---

## 三、快速加一个 Tool Skill

### 1. 建文件夹

```bash
mkdir -p server/skills/my_analysis/
```

### 2. 写 `__init__.py`（注册 Python 函数）

```python
"""My skill description."""
from __future__ import annotations
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64


@register_skill(
    name='my_analysis',
    description='一句话描述。LLM 靠这个决定是否调用，务必写清楚。',
    params=[
        ParamDef(name='real_path', type='string', description='Path to .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name'),
        ParamDef(name='threshold', type='number', description='阈值', required=False),
        ParamDef(name='method', type='string', description='方法', enum=['a', 'b'], required=False),
    ],
)
def my_analysis(real_path: str, gene: str, threshold: float = 0.5, method: str = 'a') -> dict:
    """签名必须和 ParamDef 一致。返回 dict，图片用 _img_to_base64(fig)。"""
    adata = _read_adata(real_path)
    # ... 分析逻辑 ...
    result = {'gene': gene, 'value': 0.85}
    adata.file.close()
    return result
```

### 3. 写 `SKILL.md`

按上面格式写 YAML frontmatter + 参数映射表 + 示例。

### 4. 添加 Example Prompts（前端必需）

编辑 `src/components/analysis/SkillCards.tsx`：

- 在 `EXAMPLES` 对象加示例：
```typescript
const EXAMPLES: Record<string, string[]> = {
  // ...
  my_analysis: ['Analyze my gene', 'Run my_analysis on ACE2'],
}
```
- 在 `CATEGORIES` 对应组（core/omicclaw/downstream/utility）加 name

---

## 四、参数规则

| 规则 | 说明 |
|------|------|
| `name` | 小写+下划线，全局唯一 |
| `description` | LLM 靠它决定是否调用，写具体 |
| 必需参数 | `required=True`（默认） |
| 可选参数 | `required=False` + 默认值 |
| 枚举 | `enum=['a','b']` 限制 LLM 选择 |
| `real_path` | 所有读 .h5ad 的 skill 都要有，后端自动注入 |

### 参数类型

| type | Python | 示例 |
|------|--------|------|
| `'string'` | `str` | 基因名、列名 |
| `'number'` | `float` | 阈值 |
| `'integer'` | `int` | n_genes |
| `'boolean'` | `bool` | 开关 |

### 返回值

- 必须返回 `dict`
- 图片用 `_img_to_base64(fig)` 转 base64，key 任意
- 错误返回 `{'error': '信息'}`
- 不要返回 >1MB 数据

---

## 五、公共辅助函数（`_base.py`）

| 函数 | 用途 |
|------|------|
| `_read_adata(path, backed=False)` | 读 .h5ad |
| `_img_to_base64(fig)` | 图→base64 |
| `_ensure_log1p(adata)` | OmicVerse 兼容 |
| `_gpu_init()` | GPU 加速 |
| `_init_publication_style()` | 发表级画图风格 |

---

## 六、已有 22 个 skill 清单

### Core（6）
`get_data_summary`, `get_gene_expression`, `expression_plot`, `find_marker_genes`, `differential_expression`, `find_related_genes`

### OmicClaw（6）
`aucell_pathway_scoring`, `cell_communication`, `pathway_enrichment`, `gene_regulatory_network`, `gene_annotation`, `cell_type_proportions_dct`

### Downstream（5）
`trajectory_inference`, `subcluster_annotation`, `perturbation_analysis`, `cell_fate_analysis`, `multiomics_integration`

### Utility（5）
`statistical_analysis`, `foundation_model`, `custom_visualization`, `export_tables`, `protein_interaction`

---

## 七、验证

```bash
npm test                          # vitest run
python3 -c "import sys; sys.path.insert(0,'server'); from skills import list_skills; print(len(list_skills()), 'skills')"
npx tsc --noEmit
npx vite build
python3 server/main.py --port 6000
```
