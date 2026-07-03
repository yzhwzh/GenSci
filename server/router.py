#!/usr/bin/env python3
"""ROUTER — 关键词直配 Skill（Light ROUTER 模式）

用户输入 → 关键词匹配 → 直接调 skill → 返回结果
匹配不到 → 走 LLM ReAct 循环
"""
from __future__ import annotations
import os
from typing import Callable

LIGHT_SCRIPT = os.path.join(os.path.dirname(__file__), 'literature_search', 'search_normalize.py')

ROUTER_TABLE: list[tuple[list[str], str]] = [
    (['文献', '研究', '调研', '论文', '发表', 'dataset', '数据', 'GEO', '数据库', '综述',
      'study', 'studies', 'research', 'literature', 'publication', 'review'], 'literature_search'),
    (['marker基因', 'marker gene', 'marker genes', 'top gene', '细胞标记', 'cell marker'], 'find_marker_genes'),
    (['差异表达', '差异基因', 'deg', 'differential expression', '上调基因', '下调基因'], 'differential_expression'),
    (['表达', 'expression', 'boxplot', 'barplot', '表达水平', '表达比例'], 'expression_plot'),
    (['共表达', 'co-expressed', '相关基因', 'related genes', 'correlated genes'], 'find_related_genes'),
    (['富集', '通路', 'pathway', 'enrichment', 'GO', 'KEGG', 'Reactome'], 'pathway_enrichment'),
    (['细胞通讯', 'cell communication', '配体', '受体', 'ligand', 'receptor'], 'cell_communication'),
    (['统计', '统计检验', '显著性', 'p值', 'p-value', '统计学'], 'statistical_analysis'),
    (['数据摘要', '数据概', '数据信息', 'dataset info', '有多少细胞', '有多少基因'], 'get_data_summary'),
    (['轨迹', '拟时间', 'pseudotime', 'trajectory', 'RNA velocity'], 'trajectory_inference'),
    (['注释', '细胞类型', 'cell type', '鉴定细胞'], 'subcluster_annotation'),
    (['调控网络', 'regulatory network', 'GRN', 'SCENIC', 'regulon'], 'gene_regulatory_network'),
    (['通路评分', 'AUCell', '基因集', 'gene set', '评分'], 'aucell_pathway_scoring'),
    (['多组学', 'multi-omics', 'multiomics', '整合'], 'multiomics_integration'),
    (['扰动', 'perturbation', 'knockout', '敲除', '过表达'], 'perturbation_analysis'),
    (['细胞命运', '细胞分化', 'cell fate', '分化轨迹'], 'cell_fate_analysis'),
    (['蛋白互作', 'protein interaction', 'PPI', '蛋白质网络'], 'protein_interaction'),
    (['可视化', '热图', 'heatmap', '火山图', 'volcano', '散点图'], 'custom_visualization'),
    (['导出', '表格', 'export', '下载数据', 'csv'], 'export_tables'),
    (['基础模型', 'foundation model', 'scGPT', 'Geneformer', '大模型'], 'foundation_model'),
    (['细胞比例', 'cell proportion', '细胞组成', 'cell composition'], 'cell_type_proportions_dct'),
]


def route(query: str) -> str | None:
    """Match query -> action_name or None"""
    q = query.lower()
    best_action = None
    best_count = 0
    for keywords, action in ROUTER_TABLE:
        count = sum(1 for kw in keywords if kw.lower() in q)
        if count > best_count:
            best_count = count
            best_action = action
    return best_action if best_count > 0 else None


def execute_literature_search(query: str, max_results: int = 10) -> dict:
    """Directly execute Light literature-search script and return parsed results."""
    import subprocess
    n = min(max_results, 20)
    try:
        r = subprocess.run(
            ['python3', LIGHT_SCRIPT, query, '--per-page', str(n), '--sort', 'relevance'],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'http_proxy': 'http://10.230.68.120:3128',
                 'https_proxy': 'http://10.230.68.120:3128'})
        out = r.stdout
        lines = out.strip().split('\n')
        results = []
        in_table = False
        for line in lines:
            if line.startswith('| # |'):
                in_table = True
                continue
            if in_table and line.startswith('|---'):
                continue
            if in_table and line.startswith('| '):
                cells = [c.strip() for c in line.split('|')[1:-1]]
                if len(cells) >= 3:
                    results.append({
                        'title': cells[1] if len(cells) > 1 else '',
                        'year': cells[2] if len(cells) > 2 else '',
                        'venue': cells[3] if len(cells) > 3 else '',
                        'citations': cells[4] if len(cells) > 4 else '',
                        'doi': cells[6] if len(cells) > 6 else '',
                    })
            if in_table and (not line.startswith('|') or line.startswith('[SUM')):
                in_table = False
        summary = {}
        for line in lines:
            if line.startswith('[SUMMARY]'):
                for p in line.replace('[SUMMARY] ', '').split():
                    if '=' in p:
                        k, v = p.split('=', 1)
                        summary[k] = v
        return {'results': results, 'n_results': len(results),
                'source': f"OpenAlex+Crossref+DOAJ (raw={summary.get('raw','?')}, merged={summary.get('merged','?')})"}
    except Exception as e:
        return {'results': [], 'n_results': 0, 'error': str(e)}


def route_and_execute(query: str) -> dict:
    """ROUTER 匹配并直执行；返回统一格式结果"""
    action = route(query)
    if action is None:
        return {'routed': False, 'result': None}

    if action == 'literature_search':
        result = execute_literature_search(query)
        return {'routed': True, 'action': 'literature_search', 'result': result}

    # 其他分析操作 → 调 skill 系统
    from skills import get_skill
    skill = get_skill(action)
    if skill:
        try:
            result_data = skill.func()
            return {'routed': True, 'action': action, 'result': result_data}
        except Exception as e:
            return {'routed': True, 'action': action, 'error': str(e), 'result': None}
    return {'routed': True, 'action': action, 'error': f'Unknown action: {action}', 'result': None}


# ── Gene extraction utilities (moved from intent.py) ─────────
import re as _re
GENE_PATTERN = _re.compile(r"(?<![A-Z0-9])([A-Z][A-Z0-9]{2,10}(?:-[A-Z0-9]+)?)(?![A-Z0-9])")
EXCLUDED_WORDS = {
    "ACE", "ACT", "ADD", "AGE", "ALL", "AND", "ANY", "ARE", "ASK",
    "BACK", "BEST", "BIG", "BIT", "BOX", "BUT", "CAN", "CAP", "CAR",
    "CAT", "CELL", "CELLS", "CODE", "COLD", "CORE", "CUT", "DEG",
    "DARK", "DATA", "DAY", "DID", "DOES", "DONE", "DOWN", "DROP",
    "DUAL", "DULL", "EACH", "EARL", "EAST", "EDGE", "ELSE", "ENDS",
    "EVEN", "FIVE", "FLAG", "FLAT", "FLOW", "FOLD", "FOND", "FOOD",
    "FOUR", "FREE", "FROM", "FULL", "FUND", "GAIN", "GAME",
    "GENE", "GENES", "GIFT", "GIRL", "GIVE", "GLAD", "GOAL", "GOLD",
    "GONE", "GOOD", "GRAY", "GREY", "GRID", "GROUP", "GROW",
    "HALF", "HALL", "HAND", "HANG", "HARD", "HARM", "HATE", "HAVE",
    "HEAD", "HEAL", "HEAR", "HEAT", "HELP", "HERE", "HERO", "HIGH",
    "HILL", "HINT", "HIRE", "HOLD", "HOLE", "HOME", "HOOK", "HOPE",
    "HOST", "HOUR", "HUGE", "HUNT", "HURT",
    "IDEA", "INTO", "IRON", "ITEM", "JOIN", "JUMP", "JUST", "KEEN",
    "KEEP", "KEPT", "KICK", "KIDS", "KILL", "KIND", "KING", "KISS",
    "KNEE", "KNEW", "KNIT", "KNOT", "KNOW", "LACK", "LAID", "LAKE",
    "LAMP", "LAND", "LANE", "LAST", "LATE", "LAWN", "LEAD", "LEAF",
    "LEAN", "LEAP", "LEFT", "LESS", "LIED", "LIFE", "LIFT", "LIKE",
    "LIMB", "LIME", "LIMIT", "LINE", "LINK", "LIST", "LIVE", "LOAD",
    "LOAN", "LOCK", "LOGO", "LONG", "LOOK", "LOOP", "LORD", "LOSE",
    "LOSS", "LOST", "LOUD", "LOVE", "LUCK", "LUNG", "MADE", "MAIL",
    "MAIN", "MAKE", "MALE", "MALL", "MANY", "MARK", "MASK", "MASS",
    "MATE", "MEAL", "MEAN", "MEAT", "MEET", "MENU", "MERE", "MESH",
    "MILD", "MILK", "MILL", "MIND", "MINE", "MINT", "MISS", "MODE",
    "MOON", "MORE", "MOST", "MOVE", "MUCH", "MUST", "MYTH", "NAIL",
    "NAME", "NAVY", "NEAR", "NEAT", "NECK", "NEED", "NEST", "NEW",
    "NEXT", "NICE", "NINE", "NODE", "NONE", "NORM", "NOSE", "NOTE",
    "NOUN", "NUKE", "NULL", "NUTS",
    "OKAY", "ONCE", "ONLY", "ONTO", "OPEN", "ORAL", "OUR",
    "OVER", "PACE", "PACK", "PAGE", "PAID", "PAIN", "PAIR",
    "PALE", "PALM", "PANE", "PARK", "PART", "PASS", "PAST", "PATH",
    "PEAK", "PEEL", "PEER", "PICK", "PILE", "PINE", "PINK",
    "PIPE", "PLAN", "PLAY", "PLOT", "PLUG", "PLUS",
    "POEM", "POET", "POLE", "POLL", "POLY", "POOL", "POOR", "PORT", "POST",
    "POUR", "PRAY", "PULL", "PULP", "PUMP", "PURE", "PUSH",
    "RACE", "RACK", "RAIL", "RAIN", "RANK", "RARE", "RATE",
    "READ", "REAL", "REAR", "REEL", "RENT", "REST",
    "RICE", "RICH", "RIDE", "RING", "RIOT", "RISE", "RISK", "ROAD",
    "ROCK", "ROLE", "ROLL", "ROOF", "ROOM", "ROOT", "ROPE", "ROSE",
    "RUDE", "RUIN", "RULE", "RUSH",
    "SAFE", "SAID", "SAIL", "SAKE", "SALE", "SALT", "SAME", "SAND",
    "SAVE", "SCAN", "SEAL", "SEAT", "SEED", "SEEN", "SELF", "SELL",
    "SEND", "SENT", "SET", "SHIP", "SHOE", "SHOP", "SHOT", "SHOW", "SHUT",
    "SIDE", "SIGH", "SIGN", "SILK", "SING", "SINK", "SITE",
    "SIZE", "SKIP", "SLAM", "SLAP", "SLIM", "SLIP", "SLOT", "SLOW",
    "SNAP", "SNOW", "SOAK", "SOFT", "SOIL", "SOLD", "SOLE",
    "SOME", "SONG", "SOON", "SORT", "SOUL", "SOUR",
    "SPAN", "SPEAK", "SPEC", "SPIN", "SPOT", "STAR", "STAY",
    "STEM", "STEP", "STIR", "STOP", "STUB",
    "SUIT", "SURE", "SWAP", "SWIM",
    "TAIL", "TAKE", "TALE", "TALK", "TALL", "TANK", "TAPE", "TASK",
    "TEAM", "TELL", "TEND", "TENT", "TERM", "TEST", "TEXT",
    "THAN", "THAT", "THE", "THEM", "THEN", "THIN", "THIS",
    "TIDE", "TIDY", "TILE", "TILL", "TIME", "TINY", "TIRE",
    "TOLD", "TOLL", "TONE", "TOOK", "TOOL", "TOP",
    "TOSS", "TOUR", "TOWN", "TRAP", "TRAY", "TREE", "TRIM",
    "TRIP", "TRUE", "TUBE", "TUNA", "TUNE", "TURN", "TWIN", "TYPE", "TYPES",
    "UNDO", "UNIT", "UPON",
    "VAIN", "VARY", "VAST", "VEIN", "VENT",
    "VERY", "VEST", "VIEW", "VINE", "VOID",
    "VOLT", "VOTE",
    "WADE", "WAGE", "WAIT", "WAKE", "WALK", "WALL",
    "WANT", "WARD", "WARM", "WARN", "WASH", "WAVE",
    "WEAK", "WEAR", "WEED", "WEEK", "WELL", "WENT",
    "WERE", "WEST", "WHAT", "WHEN", "WHOM", "WIDE", "WIFE", "WILD",
    "WILL", "WIND", "WINE", "WING", "WIPE", "WIRE",
    "WISE", "WISH", "WOLF", "WOOD", "WOOL",
    "WORD", "WORK", "WORM", "WRAP",
    "YARD", "YARN", "YEAR", "YELL",
    "ZEAL", "ZERO", "ZONE", "ZOOM",
}


def extract_gene(text: str) -> str | None:
    """Extract likely gene symbol from text."""
    matches = GENE_PATTERN.findall(text.upper())
    candidates = [m for m in matches if len(m) >= 2 and m not in EXCLUDED_WORDS]
    return candidates[0] if candidates else None
