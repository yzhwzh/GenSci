# GenSci Skill 开发标准

## 一、架构

```
server/skills/
├── __init__.py     ← 注册表 + 自动发现（勿改）
├── _base.py        ← 公共辅助函数（勿改）
├── skill_xxx.py    ← 你新建的 skill 文件
└── skill_yyy.py    ← 另一个 skill 文件
```

自动发现：新建 `skill_*.py` 文件后，`@register_skill` 装饰器自动注册，无需手动导入。

---

## 二、快速加一个 skill

### 1. 新建文件

```bash
touch server/skills/skill_my_analysis.py
```

### 2. 写代码

```python
"""My skill description."""
from __future__ import annotations
import numpy as np
from . import register_skill, ParamDef
from ._base import _read_adata, _img_to_base64


@register_skill(
    name='my_analysis',        # 唯一 ID，LLM 通过这个名字调用
    description='一句话描述这个 skill 做什么。LLM 靠这个决定是否调用，务必写清楚。',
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

### 3. 加前端卡片

编辑 `src/components/analysis/SkillCards.tsx`：

- 在 `SKILLS` 数组加条目（name, description, params, use_when, examples）
- 在 `SKILL_ICONS` 加图标映射

---

## 三、参数规则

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

## 四、公共辅助函数（`_base.py`）

| 函数 | 用途 |
|------|------|
| `_read_adata(path, backed=False)` | 读 .h5ad |
| `_img_to_base64(fig)` | 图→base64 |
| `_ensure_log1p(adata)` | OmicVerse 兼容 |
| `_gpu_init()` | GPU 加速 |
| `_init_publication_style()` | 发表级画图风格 |

---

## 五、文件分类

| 文件 | 放什么 |
|------|--------|
| `skill_core.py` | 基础分析（表达、marker、DEG 等） |
| `skill_omicos.py` | OmicOS 改编 |
| `skill_downstream.py` | 下游分析（轨迹、扰动、亚群等） |
| `skill_utility.py` | 通用工具（统计、可视化、导出等） |
| 新建 `skill_xxx.py` | 全新领域 |

---

## 六、已有 22 个 skill 清单

### Core（6）
`get_data_summary`, `get_gene_expression`, `expression_plot`, `find_marker_genes`, `differential_expression`, `find_related_genes`

### OmicOS（6）
`aucell_pathway_scoring`, `cell_communication`, `pathway_enrichment`, `gene_regulatory_network`, `gene_annotation`, `cell_type_proportions_dct`

### Downstream（5）
`trajectory_inference`, `subcluster_annotation`, `perturbation_analysis`, `cell_fate_analysis`, `multiomics_integration`

### Utility（5）
`statistical_analysis`, `foundation_model`, `custom_visualization`, `export_tables`, `protein_interaction`

---

## 七、验证

```bash
python3 -c "import sys; sys.path.insert(0,'server'); from skills import list_skills; print(len(list_skills()), 'skills')"
npx tsc --noEmit
npx vite build
python3 server/main.py --port 6000
```
