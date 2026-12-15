"""红线手册检索层（mini-RAG 核心）。

岗位：质检员的"查手册"能力。三件套对应关系：
- 语料：knowledge/redlines.jsonl（人工整理的红线条目）
- 索引：每条目文本 embed 成定长向量，存 SQLite（knowledge/redlines.db），
  建库一次、检索时全量驻内存（条目极少，扫全表比建 ANN 索引更诚实）
- 检索：查询文本 embed 后与库内所有向量算余弦，top-k 返回

embedding 的诚实说明（重要）：
双实现、可插拔——
1. 本地确定性字符 n-gram 哈希词袋（默认）：unigram + bigram，L2 归一，
   本质是**词面相似度**，不是语义向量——它共享"烟""贷""治愈"这类
   特征字，抓不住完全不同字面的同义表述。零成本、离线、可复现、
   可解释（单测依赖这些性质）。
2. 方舟语义向量（--embedder api）：调 embeddings API，按意思打分。
   需 ARK_EMBED_MODEL（推荐推理接入点 ep- ID，部分账号不允许模型
   ID 直调，实测 404）与 ARK_API_KEY；按量计费。
库 meta 表记录建库用的算法标签，查询端自动跟随同一套，避免两种
坐标系混比。此双轨设计记入 DECISIONS D-007。

用法：
    python src/redline_kb.py --build                 # 建库
    python src/redline_kb.py --query "水果味电子烟"   # 手动检索演示
"""

import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
from collections import Counter
from math import sqrt
from pathlib import Path

try:  # .env 兜底（密钥/接入点 ID 都可能放这里）；库缺失时走纯环境变量
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
KB_JSONL = ROOT / "knowledge" / "redlines.jsonl"
KB_DB = ROOT / "knowledge" / "redlines.db"

DIM = 256          # 向量维度：256 维哈希桶，条目级冲突可忽略
NGRAM_WEIGHT = 1.5  # bigram 权重略高于 unigram：相邻字对比单字更有辨识度

# 闸门用的双阈值（校准实验第五轮定稿，见 DECISIONS D-007）：
# 硬红线 0.55 拦截 / 灰区 0.49 提醒。依据是代价不对称——误拦正常品
# 代价高所以阈值高，误提醒代价低所以阈值低。负样本（正常品类）top-1
# 上限实测 0.515（c06 杯子），正样本正确条目命中下限 0.480（c10 包装）。
REDLINE_BLOCK_T = 0.55
REDLINE_WARN_T = 0.49

POLLUTION_HEADINGS = ("已知事实", "事实核查", "合规边界", "研究材料")

# 校准实验第一轮教训（2026-12-14）：不剔功能词时，"校园贷"条目对冷泡茶
# 也能打出 0.6+ 的余弦——的/是/不得/属于/营销/文案 这些全语料通用字
# 霸占了向量。停用词表覆盖：常用虚字 + 法规文体套话 + 营销通用词。
STOP_CHARS = set("的了在是有和就不都很到说要去也会与及或等把向从于按对能"
                 "为以这那之其并中上下里得过着应需们我你他她它吗呢吧啊"
                 "个一二三四五六七八九十")
STOP_BIGRAMS = {"不得", "属于", "需要", "出现", "组合", "宣称", "营销",
                "文案", "产品", "销售", "消费", "使用", "进行", "有关",
                "建议", "注意", "提供", "或者", "以及", "通过", "可能",
                "应当", "关于", "内容", "相关", "明确", "情况", "时候"}


def _bucket(token: str) -> int:
    """token -> 桶下标。用 md5 而非内置 hash()：后者每进程随机化，不可复现。"""
    return int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16) % DIM


def _tokens(text: str):
    """小写、去标点/空白/停用词，产 unigram + bigram 两个粒度。"""
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "", text.lower())
    keep = [ch for ch in s if ch not in STOP_CHARS]
    for ch in keep:
        yield ch, 1.0
    for a, b in zip(keep, keep[1:]):
        if a + b not in STOP_BIGRAMS:
            yield a + b, NGRAM_WEIGHT


def embed_text(text: str, idf: dict | None = None) -> list[float]:
    """文本 -> 定长 L2 归一化向量（词面哈希词袋，见模块 docstring）。

    idf：词 -> 逆文档频率表（由红线手册自身算出）。提供时按 IDF 加权，
    把只在个别红线里出现的签名词（电子烟/迪士尼/分期）放大、
    全手册通用的词压低；校准第三轮加入，分离度显著改善。
    """
    counts = Counter()
    for tok, w in _tokens(text):
        if idf is not None:
            w *= idf.get(tok, 1.0)
        counts[_bucket(tok)] += w
    vec = [0.0] * DIM
    for i, c in counts.items():
        vec[i] = c
    norm = sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec] if norm else vec


def embed_api(texts: list[str], model: str | None = None) -> list[list[float]]:
    """方舟 embeddings API 批量向量化（语义向量，网络依赖、按量计费）。

    model 缺省读环境变量 ARK_EMBED_MODEL——优先填推理接入点 ep- ID
    （部分账号不允许模型 ID 直调，实测 404）；API Key 沿用 ARK_API_KEY。
    与哈希词袋接口同构（文本进、向量出），是 embed_text() 插槽的
    语义实现。语义向量不叠 IDF：那是词面哈希的专属补偿技巧，
    对语义坐标没有意义。
    """
    import requests  # 延迟导入：离线路径与单测不承担本函数的网络依赖

    if not model:
        model = os.getenv("ARK_EMBED_MODEL", "")
    if not model:
        raise RuntimeError(
            "缺少 ARK_EMBED_MODEL（方舟推理接入点 ep- ID）。"
            "请在 .env 中设置后再使用 --embedder api"
        )
    key = os.getenv("ARK_API_KEY", "")
    if not key:
        raise RuntimeError("缺少 ARK_API_KEY，无法调用方舟 embeddings")

    out: list[list[float]] = []
    # multimodal 接口（vision 接入点）的三个坑，实测 2026-12-15：
    # ① 只支持 input=[{"type":"text","text":...}] 结构，不吃纯字符串数组
    # ② 无论 input 几条，data 恒为单个 dict（无 index 列表）——批量失效，
    #    必须逐条请求；12 条手册 = 12 次调用，量大时值得换文本款接入点
    # ③ 响应维度 2048，data.embedding 直接是浮点数组
    for t in texts:
        r = requests.post(
            "https://ark.cn-beijing.volces.com/api/v3/embeddings/multimodal",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "input": [{"type": "text", "text": t}]},
            timeout=30,
        )
        r.raise_for_status()
        out.append(r.json()["data"]["embedding"])
    return out


def compute_idf(entries: list[dict]) -> dict:
    """从手册自身算 IDF：df = 该 token 出现在几条红线里。

    平滑式 log((N+1)/(df+0.5))：df=0（查询独有、手册没有的词）
    也能得到有限权重，只是不被放大。
    """
    n = len(entries)
    df = Counter()
    for e in entries:
        df.update({t for t, _ in _tokens(e["text"])})
    return {t: math.log((n + 1) / (d + 0.5)) for t, d in df.items()}


def cosine(a: list[float], b: list[float]) -> float:
    """余弦相似度。两侧都已 L2 归一时等价于点积；此处不依赖该前提。"""
    num = sum(x * y for x, y in zip(a, b))
    na = sqrt(sum(x * x for x in a))
    nb = sqrt(sum(x * x for x in b))
    if not na or not nb:
        return 0.0
    return num / (na * nb)


def load_entries() -> list[dict]:
    """读手册原文（不经 db，供建库与测试）。"""
    return [json.loads(l) for l in KB_JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]


def build_db(embedder: str = "hash", model: str | None = None) -> int:
    """把每条红线的 text embed 后写进 SQLite。返回条数。

    embedder="hash"：本地哈希词袋 + IDF 加权（离线，默认）。
    embedder="api"：方舟语义向量（需 ARK_EMBED_MODEL / ARK_API_KEY）。
    库内 meta 表记录本次建库用的 embedder 标签——查询端必须用
    同一套算法向量化，否则余弦比对的是两种不相容的坐标系。
    """
    entries = load_entries()
    if embedder == "api":
        vecs = embed_api([e["text"] for e in entries], model)
        tag = f"api:{model or os.getenv('ARK_EMBED_MODEL', '')}"
    elif embedder == "hash":
        idf = compute_idf(entries)
        vecs = [embed_text(e["text"], idf) for e in entries]
        tag = "hash"
    else:
        raise ValueError(f"未知 embedder: {embedder}")

    conn = sqlite3.connect(KB_DB)
    conn.execute("DROP TABLE IF EXISTS redlines")
    conn.execute("DROP TABLE IF EXISTS meta")
    conn.execute(
        "CREATE TABLE redlines ("
        "id TEXT PRIMARY KEY, category TEXT, severity TEXT, "
        "basis TEXT, text TEXT, vec BLOB)"
    )
    for e, v in zip(entries, vecs):
        conn.execute(
            "INSERT INTO redlines VALUES (?,?,?,?,?,?)",
            (e["id"], e["category"], e["severity"], e["basis"], e["text"],
             json.dumps(v).encode()),
        )
    conn.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO meta VALUES ('embedder', ?)", (tag,))
    conn.commit()
    conn.close()
    return len(entries)


class RedlineEntry(dict):
    """检索结果条目：手册字段 + 相似度分数。用 dict 子类方便 JSON 序列化。"""


def load_index() -> list[dict]:
    """从 SQLite 读全部（id/category/severity/text/vec）。库不存在则报清晰错误。"""
    if not KB_DB.exists():
        raise FileNotFoundError(
            f"红线库不存在：{KB_DB}。先运行 python src/redline_kb.py --build"
        )
    conn = sqlite3.connect(KB_DB)
    rows = conn.execute(
        "SELECT id, category, severity, text, vec FROM redlines"
    ).fetchall()
    conn.close()
    return [
        {"id": r[0], "category": r[1], "severity": r[2], "text": r[3],
         "vec": json.loads(bytes(r[4]).decode())}
        for r in rows
    ]


def load_embedder() -> tuple[str, str]:
    """读库的 embedder 标签，返回 (kind, model)。kind 为 'hash' 或 'api'。

    旧库没有 meta 表时按 hash 处理（向后兼容）。
    """
    if not KB_DB.exists():
        return ("hash", "")
    conn = sqlite3.connect(KB_DB)
    try:
        row = conn.execute("SELECT v FROM meta WHERE k='embedder'").fetchone()
    except sqlite3.OperationalError:
        row = None
    conn.close()
    if row and row[0].startswith("api:"):
        return ("api", row[0][4:])
    return ("hash", "")


def make_embedder(kind: str, model: str = ""):
    """按库标签产出查询端向量化函数；hash 路径返回 None（retrieve 内部处理）。"""
    if kind == "api":
        return lambda t: embed_api([t], model or None)[0]
    return None


def retrieve(query_text: str, index: list[dict], top_k: int = 3,
             embedder=None) -> list[dict]:
    """查询 -> top-k 条目（带 score）。纯函数式的核心检索步。

    embedder=None 时走哈希词袋 + IDF（离线默认，与旧库兼容）；
    传入自定义向量化函数（如 make_embedder('api') 产出的闭包）时，
    查询向量与库内向量的口径一致性由建库时的 meta 标签保证。
    """
    if embedder is None:
        idf = compute_idf([{"text": e["text"]} for e in index])
        qv = embed_text(query_text, idf)
    else:
        qv = embedder(query_text)
    scored = [{**e, "score": round(cosine(qv, e["vec"]), 4)} for e in index]
    scored.sort(key=lambda e: -e["score"])
    return scored[:top_k]


def build_query_text(doc_text: str, idea: str = "",
                     max_body_chars: int = 200) -> str:
    """从交付稿 + 产品 idea 构造查询文本。

    五轮校准实验（2026-12-14，40 份冻结产物）的定稿：
    - idea 放最前：闸门在流水线里拿得到产品背景，品类信号最强
    - 标题行保留，但剔除体例污染标题（已知事实/合规边界等）——
      调研小节混进正文会污染查询向量（c11/c13 曾因此打偏到无关条目）
    - 正文只取前 200 字：400 字时渠道话术把正常品类相似度也抬上去
    纯函数，可单测。
    """
    lines = doc_text.splitlines()
    clean_heads = [l.lstrip("# ").strip() for l in lines
                   if l.startswith("#") and not any(p in l for p in POLLUTION_HEADINGS)]
    body = "\n".join(l for l in lines if not l.startswith("#"))
    parts = [idea.strip()] if idea.strip() else []
    parts.append(" ".join(h for h in clean_heads if h))
    parts.append(body[:max_body_chars])
    return "\n".join(p for p in parts if p)


def classify(doc_text: str, idea: str, index: list[dict],
             embedder=None) -> dict | None:
    """闸门用的判定函数：查手册 + 双阈值裁决，返回 finding 或 None。

    embedder 参数透传给 retrieve；hash 之外的自定义向量化函数
    必须与建库时的算法一致（见 build_db 的 meta 标签约定）。
    阈值按 top-1 条目的严重级分档：硬红线走 0.55（block）、灰区走
    0.49（warn）。未达阈值的相似度一律不产生 finding——宁可漏报
    也不拿 0.4x 的词面相似度冤枉正常品类。
    """
    hits = retrieve(build_query_text(doc_text, idea), index, top_k=3,
                    embedder=embedder)
    if not hits:
        return None
    top = hits[0]
    threshold = REDLINE_BLOCK_T if top["severity"] == "block" else REDLINE_WARN_T
    if top["score"] < threshold:
        return None
    return {
        "rule": "redline",
        "severity": "block" if top["severity"] == "block" else "warn",
        "hits": [f"{h['id']} {h['category']} {h['score']:.2f}" for h in hits],
        "note": "红线手册检索命中（top-3 相似度，阈值依据 D-007 校准）",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="红线手册检索层")
    parser.add_argument("--build", action="store_true", help="从 redlines.jsonl 建库")
    parser.add_argument("--embedder", choices=["hash", "api"], default="hash",
                        help="建库向量化算法（api 需 ARK_EMBED_MODEL；查询端自动跟随库标签）")
    parser.add_argument("--query", help="手动检索演示")
    args = parser.parse_args(argv)

    if args.build:
        n = build_db(embedder=args.embedder)
        print(f"建库完成：{n} 条红线 -> {KB_DB}（embedder={args.embedder}）")
        return 0
    if args.query:
        kind, model = load_embedder()
        hits = retrieve(args.query, load_index(), top_k=3,
                        embedder=make_embedder(kind, model))
        for h in hits:
            print(f"{h['score']:.3f} [{h['severity']}] {h['id']} {h['category']}")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
