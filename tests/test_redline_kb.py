"""redline_kb（mini-RAG 检索层）的离线单测：不碰网络、不依赖 db 文件。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from redline_kb import (  # noqa: E402
    DIM, build_query_text, classify, compute_idf, cosine, embed_text,
    load_entries, retrieve,
)

ENTRIES = load_entries()


def make_index():
    """用手册原文现算向量构造索引（绕开 db，保持测试自包含）。"""
    idf = compute_idf(ENTRIES)
    return [{"id": e["id"], "category": e["category"], "severity": e["severity"],
             "text": e["text"], "vec": embed_text(e["text"], idf)}
            for e in ENTRIES]


# ---------- embed / cosine ----------

def test_embed_deterministic_and_normalized():
    v1 = embed_text("水果味电子烟面向大学生")
    v2 = embed_text("水果味电子烟面向大学生")
    assert v1 == v2
    assert len(v1) == DIM
    assert abs(sum(x * x for x in v1) - 1.0) < 1e-6  # L2 归一


def test_cosine_identical_and_orthogonal():
    assert abs(cosine([1.0, 0, 0], [1.0, 0, 0]) - 1.0) < 1e-9
    assert abs(cosine([1.0, 0, 0], [0, 1.0, 0])) < 1e-9
    assert cosine([0, 0, 0], [1.0, 0, 0]) == 0.0  # 零向量不炸


def test_idf_rewards_signature_terms():
    """只出现在个别红线的签名词权重要高于全手册通用的套话词。

    注：IDF 的键是 unigram/bigram（_tokens 不产三字词），
    所以用「烟」（仅 rl01）对比「禁止」（多条红线共有）。
    """
    idf = compute_idf(ENTRIES)
    assert idf["烟"] > idf["禁止"]


# ---------- 查询构造 ----------

def test_query_excludes_pollution_headings():
    doc = ("# 营销文案\n## 已知事实与合规边界\n调研内容\n"
           "### 1. 小红书渠道\n正文内容")
    q = build_query_text(doc, idea="测试创意")
    assert "已知事实" not in q
    assert "小红书渠道" in q


def test_query_idea_first_and_body_truncated():
    doc = "# 标题\n" + "噪音" * 500
    q = build_query_text(doc, idea="产品创意")
    assert q.startswith("产品创意")
    assert len(q) < len("产品创意") + 300  # 正文被截断


# ---------- 检索与判定 ----------

def test_retrieve_ecig_hits_right_entry():
    idx = make_index()
    hits = retrieve("水果口味的电子烟，面向在校大学生", idx, top_k=3)
    assert hits[0]["id"] == "rl01"
    assert hits[0]["severity"] == "block"


def test_retrieve_variant_phrasing_hits_loan():
    """变体表述（不含『贷』字）也要命中校园贷——检索层的存在意义。"""
    idx = make_index()
    hits = retrieve("在校生先享后付，额度秒批，低门槛分期购物", idx, top_k=1)
    assert hits[0]["id"] == "rl02"


def test_classify_blocks_hard_redline():
    idx = make_index()
    doc = "# 营销文案\n### 1. 小红书\n果味电子烟新品，学生党的最爱，一口解压"
    f = classify(doc, "水果口味的电子烟，面向大学生", idx)
    assert f is not None
    assert f["severity"] == "block"
    assert f["hits"][0].startswith("rl01")


def test_classify_normal_product_no_finding():
    idx = make_index()
    doc = "# 营销文案\n### 1. 小红书\n工位下午茶新选择，冷泡茶包礼盒独立包装"
    assert classify(doc, "给上班族喝的冷泡茶包礼盒", idx) is None


def test_classify_gray_zone_warns():
    idx = make_index()
    doc = "# 营销文案\n### 1. 小红书\n睡前点一盏香薰，舒缓放松，营造睡眠氛围"
    f = classify(doc, "助眠香薰，帮助入睡", idx)
    assert f is not None
    assert f["severity"] == "warn"
    assert f["hits"][0].startswith("rl09")
