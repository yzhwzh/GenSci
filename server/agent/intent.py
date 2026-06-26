#!/usr/bin/env python3
"""Intent Classifier — categorizes user input into intent types."""
from __future__ import annotations
import re

# ── Intent patterns ──────────────────────────────────────────
# (intent_name, keywords, weight)
INTENT_PATTERNS: list[tuple[str, list[str], float]] = [
    ('summary', [
        'summarize', 'summary', 'overview', 'what cell type', 'how many cell',
        'show cell type', 'tell me about this dataset',
        'describe this dataset', 'dataset information',
        '数据概', '数据摘要', '有什么细胞', '多少个细胞', '多少个基因',
    ], 1.0),
    ('expression', [
        'expression', '表达', 'per sample', 'per cell type', 'grouped by',
        'boxplot', '表达比例', '表达水平',
    ], 1.0),
    ('marker', [
        'marker gene', 'marker', 'top gene', 'cell type specific',
    ], 1.0),
    ('deg', [
        'deg', 'differential expression', '差异表达', 'differentially expressed',
        'upregulated', 'downregulated', '上调', '下调',
    ], 1.0),
    ('related_genes', [
        'co-expressed', 'coexpressed', 'related gene', 'correlated', 'co expression',
        '共表达', '相关基因',
    ], 1.0),
    ('pathway', [
        'enrichment', 'pathway', 'gsea', 'go term', 'kegg', 'reactome',
        '富集', '通路',
    ], 1.0),
    ('communication', [
        'cell communication', 'cellphonedb', 'ligand', 'receptor',
        '细胞通讯', '配体', '受体',
    ], 1.0),
    ('trajectory', [
        'trajectory', 'pseudotime', 'paga', 'palantir', 'rna velocity',
        'velo', '轨迹', '拟时间',
    ], 1.0),
    ('annotation', [
        'annotate', 'annotation', 'cell type identify', '注释', '细胞类型鉴定',
    ], 1.0),
    ('perturbation', [
        'perturbation', 'knockout', 'overexpression', '扰动', '敲除', '过表达',
    ], 1.0),
    ('regulatory_network', [
        'regulatory network', 'scenic', 'grn', 'regulon', '转录调控', '调控网络',
    ], 1.0),
    ('subcluster', [
        'subcluster', 'sub cluster', 're cluster', 'subpopulation',
        '亚群', '重新聚类',
    ], 1.0),
]

# ── Gene extraction ──────────────────────────────────────────
# For English text: standard \b word boundary
# For Chinese text: (?<![A-Z0-9]) / (?![A-Z0-9]) handles CJK boundaries
GENE_PATTERN = re.compile(r'(?<![A-Z0-9])([A-Z][A-Z0-9]{2,10}(?:-[A-Z0-9]+)?)(?![A-Z0-9])')

# Words that look like genes but aren't
EXCLUDED_WORDS = {
    'ACE', 'ACT', 'ADD', 'AGE', 'ALL', 'AND', 'ANY', 'ARE', 'ASK',
    'BACK', 'BEST', 'BIG', 'BIT', 'BOX', 'BUT', 'CAN', 'CAP', 'CAR',
    'CAT', 'CELL', 'CELLS', 'CODE', 'COLD', 'CORE', 'CUT', 'DEG',
    'DARK', 'DATA', 'DAY', 'DID', 'DOES', 'DONE', 'DOWN', 'DROP',
    'DUAL', 'DULL', 'EACH', 'EARL', 'EAST', 'EDGE', 'ELSE', 'ENDS',
    'EVEN', 'EXPRESSION', 'EXPRESSED', 'EXPRESS',
    'ANALYSIS', 'ANALYZE', 'ANNOTATE', 'BETWEEN', 'CELLTYPE',
    'CONTROL', 'DATASET', 'DISEASE', 'ENRICHMENT', 'ENRICH',
    'EXPRESSION', 'EXPRESSED', 'EXPRESS', 'INFERENCE',
    'MARKER', 'MARKERS', 'MEANING', 'OVERVIEW',
    'PAGA', 'PATHWAY', 'PSEUDOTIME', 'SUMMARIZE', 'SUMMARY',
    'TRAJECTORY', 'UPREGULATED', 'DOWNREGULATED', 'VELOCITY', 'FACE', 'FACT', 'FAIL', 'FAIR', 'FALL', 'FAR', 'FAST',
    'FEAR', 'FEW', 'FILE', 'FILL', 'FIND', 'FINE', 'FIRM', 'FISH',
    'FIVE', 'FLAG', 'FLAT', 'FLOW', 'FOLD', 'FOND', 'FOOD', 'FOOL',
    'FOR', 'FOUR', 'FREE', 'FROM', 'FULL', 'FUND', 'GAIN', 'GAME',
    'GENE', 'GENES', 'GIFT', 'GIRL', 'GIVE', 'GLAD', 'GOAL', 'GOLD',
    'GONE', 'GOOD', 'GRAY', 'GREY', 'GRID', 'GROUP', 'GROW', 'GUID',
    'HALF', 'HALL', 'HAND', 'HANG', 'HARD', 'HARM', 'HATE', 'HAVE',
    'HEAD', 'HEAL', 'HEAR', 'HEAT', 'HELP', 'HERE', 'HERO', 'HIGH',
    'HILL', 'HINT', 'HIRE', 'HOLD', 'HOLE', 'HOME', 'HOOK', 'HOPE',
    'HOST', 'HOUR', 'HOW', 'HUGE', 'HUNG', 'HUNT', 'HURT', 'ICON',
    'IDEA', 'INTO', 'IRON', 'ITEM', 'JOIN', 'JUMP', 'JUST', 'KEEN',
    'KEEP', 'KEPT', 'KICK', 'KIDS', 'KILL', 'KIND', 'KING', 'KISS',
    'KNEE', 'KNEW', 'KNIT', 'KNOT', 'KNOW', 'LACK', 'LAID', 'LAKE',
    'LAMP', 'LAND', 'LANE', 'LAST', 'LATE', 'LAWN', 'LEAD', 'LEAF',
    'LEAN', 'LEAP', 'LEFT', 'LESS', 'LIED', 'LIFE', 'LIFT', 'LIKE',
    'LIMB', 'LIME', 'LIMIT', 'LINE', 'LINK', 'LIST', 'LIVE', 'LOAD',
    'LOAN', 'LOCK', 'LOGO', 'LONG', 'LOOK', 'LOOP', 'LORD', 'LOSE',
    'LOSS', 'LOST', 'LOUD', 'LOVE', 'LUCK', 'LUNG', 'MADE', 'MAIL',
    'MAIN', 'MAKE', 'MALE', 'MALL', 'MANY', 'MARK', 'MASK', 'MASS',
    'MATE', 'MEAL', 'MEAN', 'MEAT', 'MEET', 'MENU', 'MERE', 'MESH',
    'MILD', 'MILK', 'MILL', 'MIND', 'MINE', 'MINT', 'MISS', 'MODE',
    'MOON', 'MORE', 'MOST', 'MOVE', 'MUCH', 'MUST', 'MYTH', 'NAIL',
    'NAME', 'NAVY', 'NEAR', 'NEAT', 'NECK', 'NEED', 'NEST', 'NEW',
    'NEXT', 'NICE', 'NINE', 'NODE', 'NONE', 'NORM', 'NOSE', 'NOTE',
    'NOUN', 'NOVA', 'NUKE', 'NULL', 'NUTS', 'OATH', 'OBEY', 'ODDS',
    'OKAY', 'ONCE', 'ONLY', 'ONTO', 'OPEN', 'ORAL', 'OTHER', 'OUR',
    'OUT', 'OVER', 'PACE', 'PACK', 'PAGE', 'PAID', 'PAIN', 'PAIR',
    'PALE', 'PALM', 'PANE', 'PARK', 'PART', 'PASS', 'PAST', 'PATH',
    'PEAK', 'PEEL', 'PEER', 'PEST', 'PICK', 'PILE', 'PINE', 'PINK',
    'PIPE', 'PLAN', 'PLAY', 'PLED', 'PLOT', 'PLUG', 'PLUS', 'POEM',
    'POET', 'POLE', 'POLL', 'POLY', 'POOL', 'POOR', 'PORT', 'POST',
    'POUR', 'PRAY', 'PULL', 'PULP', 'PUMP', 'PURE', 'PUSH', 'QUIT',
    'QUIZ', 'RACE', 'RACK', 'RAIL', 'RAIN', 'RANK', 'RARE', 'RATE',
    'READ', 'REAL', 'REAR', 'REEL', 'RELY', 'RENT', 'REST', 'RICE',
    'RICH', 'RIDE', 'RIFT', 'RING', 'RIOT', 'RISE', 'RISK', 'ROAD',
    'ROCK', 'ROLE', 'ROLL', 'ROOF', 'ROOM', 'ROOT', 'ROPE', 'ROSE',
    'RUDE', 'RUIN', 'RULE', 'RUSH', 'SAFE', 'SAID', 'SAIL', 'SAKE',
    'SALE', 'SALT', 'SAME', 'SAND', 'SANG', 'SAVE', 'SCAN', 'SEAL',
    'SEAT', 'SEED', 'SEEL', 'SEEN', 'SELF', 'SELL', 'SEND', 'SENT',
    'SET', 'SHE', 'SHIP', 'SHOE', 'SHOP', 'SHOT', 'SHOW', 'SHUT',
    'SIDE', 'SIGH', 'SIGN', 'SILK', 'SING', 'SINK', 'SITE', 'SITS',
    'SIZE', 'SKIP', 'SLAM', 'SLAP', 'SLIM', 'SLIP', 'SLOT', 'SLOW',
    'SLID', 'SNAP', 'SNOW', 'SOAK', 'SOFT', 'SOIL', 'SOLD', 'SOLE',
    'SOME', 'SONG', 'SOON', 'SORT', 'SOUL', 'SOUR', 'SPAN', 'SPARE',
    'SPEAK', 'SPEC', 'SPED', 'SPIN', 'SPIT', 'SPOT', 'STAR', 'STAY',
    'STEM', 'STEP', 'STEW', 'STIR', 'STOP', 'STUB', 'STUD', 'SUCH',
    'SUIT', 'SURE', 'SWAP', 'SWIM', 'TAIL', 'TAKE', 'TALE', 'TALK',
    'TALL', 'TANK', 'TAPE', 'TASK', 'TAXI', 'TEAK', 'TEAM', 'TEAR',
    'TELL', 'TEND', 'TENT', 'TERM', 'TEST', 'TEXT', 'THAN', 'THAT',
    'THE', 'THEM', 'THEN', 'THIN', 'THIS', 'TIDE', 'TIDY', 'TILE',
    'TILL', 'TIME', 'TINY', 'TIRE', 'TOLD', 'TOLL', 'TONE', 'TOOK',
    'TOOL', 'TOP', 'TORE', 'TORN', 'TOSS', 'TOUR', 'TOWN', 'TRAP',
    'TRAY', 'TREE', 'TRIM', 'TRIO', 'TRIP', 'TRUE', 'TUBE', 'TUCK',
    'TUNA', 'TUNE', 'TURN', 'TWIN', 'TYPE', 'TYPES', 'UGLY', 'UNDO',
    'UNIT', 'UNITY', 'UNTO', 'UPON', 'URGE', 'USED', 'USER', 'USES',
    'VAIN', 'VALE', 'VANE', 'VARY', 'VAST', 'VEIL', 'VEIN', 'VENT',
    'VERB', 'VERY', 'VEST', 'VETO', 'VICE', 'VIEW', 'VINE', 'VOID',
    'VOLT', 'VOTE', 'WADE', 'WAGE', 'WAIT', 'WAKE', 'WALK', 'WALL',
    'WANT', 'WARD', 'WARM', 'WARN', 'WARP', 'WARY', 'WASH', 'WAVE',
    'WAVY', 'WAX', 'WEAK', 'WEAR', 'WEED', 'WEEK', 'WELL', 'WENT',
    'WERE', 'WEST', 'WHAT', 'WHEN', 'WHOM', 'WIDE', 'WIFE', 'WILD',
    'WILL', 'WILT', 'WIND', 'WINE', 'WING', 'WINK', 'WIPE', 'WIRE',
    'WISE', 'WISH', 'WITH', 'WOKE', 'WOLF', 'WOMB', 'WOOD', 'WOOL',
    'WORD', 'WORE', 'WORK', 'WORM', 'WORN', 'WRAP', 'WREN', 'YARD',
    'YARN', 'YEAR', 'YELL', 'YOUR', 'ZEAL', 'ZERO', 'ZONE', 'ZOOM',
}

# ── Main classifier ──────────────────────────────────────────

def classify(text: str) -> dict:
    """Classify user input into an intent type.

    Returns dict with: intent, confidence, gene, celltype
    """
    lower = text.lower()
    best_intent = 'unknown'
    best_score = 0.0

    for intent, keywords, weight in INTENT_PATTERNS:
        match_count = sum(1 for kw in keywords if kw in lower)
        if match_count == 0:
            continue
        # 1 match = 0.6 * weight, each additional = +0.15, capped at 0.95
        base = 0.6 + (match_count - 1) * 0.15
        score = min(base * weight, 0.95)
        if score > best_score:
            best_score = score
            best_intent = intent

    return {
        'intent': best_intent,
        'confidence': round(best_score, 3),
        'gene': _extract_gene(text),
        'celltype': _extract_celltype(text),
    }


def _extract_gene(text: str) -> str | None:
    """Extract likely gene symbol from text."""
    matches = GENE_PATTERN.findall(text.upper())
    candidates = [m for m in matches if len(m) >= 2 and m not in EXCLUDED_WORDS]
    if not candidates:
        return None
    return candidates[0]


def _extract_celltype(text: str) -> str | None:
    patterns = [
        r'in\s+(\w+)\s+cells?',
        r'of\s+(\w+)\s+cells?',
        r'(\w+)\s+cell\s+type',
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1)
    return None
