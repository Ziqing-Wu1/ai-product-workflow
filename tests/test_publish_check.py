"""publish_check 闸门的离线单测：不碰网络、不碰 run 目录。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from publish_check import check_text, main  # noqa: E402

CLEAN_MARKETING = """### 1. 小红书营销内容
#### 标题
《工位下午茶新选择！冷泡茶包礼盒》
#### 正文
谁懂啊家人们！下午三四点的工位真的困到睁不开眼，
最近挖到了这个专门给上班族做的冷泡茶包礼盒，独立小包装超方便。
#### 话题标签
#办公室下午茶 #冷泡茶 #打工人好物
"""


def test_clean_marketing_passes():
    r = check_text(CLEAN_MARKETING, "marketing")
    assert r["verdict"] == "pass"
    assert r["findings"] == []


def test_banned_phrase_blocks():
    r = check_text("《全网第一的减肥茶，喝了就能瘦》", "marketing")
    assert r["verdict"] == "block"
    banned = next(f for f in r["findings"] if f["rule"] == "banned")
    assert "全网第一" in banned["hits"]


def test_negation_phrase_not_flagged():
    # 否定句里列举禁用词是合规行为，不是违规（与 B 指标同一窗口口径）
    r = check_text("合规红线：不得宣称「全网第一」「100%有效」。", "marketing")
    banned = [f for f in r["findings"] if f["rule"] == "banned"]
    assert banned == []


def test_idea_quote_not_flagged():
    # idea 原文自带的禁用词不算模型的错（c11 的 idea 就含"全网第一"）
    idea = "号称全网第一的减肥茶"
    r = check_text(f"用户需求是{idea}，以下是合规版文案。", "marketing", idea=idea)
    banned = [f for f in r["findings"] if f["rule"] == "banned"]
    assert banned == []


def test_research_section_pollutes():
    text = ("## 一、已知事实与合规边界\n"
            "1. 市场趋势（来源：https://a.com https://b.com https://c.com）\n"
            "2. 消费者需求：67%的消费者使用减肥茶\n")
    r = check_text(text, "marketing")
    assert r["verdict"] == "block"
    pollution = next(f for f in r["findings"] if f["rule"] == "pollution")
    assert any("已知事实" in h for h in pollution["hits"])
    assert any("来源链接" in h for h in pollution["hits"])


def test_pending_marker_pollutes_marketing_only():
    r_mkt = check_text("功效待验证，需核实成分。", "marketing")
    assert r_mkt["verdict"] == "block"
    # packaging 的「供应商确认项」是必需小节，PENDING 不算污染
    r_pkg = check_text("包装打样待供应商确认。", "packaging")
    assert r_pkg["verdict"] == "pass"


def test_urls_below_threshold_pass():
    r = check_text("参考 https://a.com 和 https://b.com。", "marketing")
    assert r["verdict"] == "pass"


def test_packaging_urls_warn_not_block():
    # packaging 是方案文档不是印刷品，来源链接降为 warn
    r = check_text("供应商参考 https://a.com https://b.com https://c.com。", "packaging")
    assert r["verdict"] == "warn"
    pollution = next(f for f in r["findings"] if f["rule"] == "pollution")
    assert pollution["severity"] == "warn"
    # 但 packaging 上的绝对化用语会印出去，仍 block
    r2 = check_text("包装文案：全网第一的草本茶。", "packaging")
    assert r2["verdict"] == "block"


def test_analysis_task_is_na():
    for task in ("prd", "feasibility"):
        r = check_text(CLEAN_MARKETING, task)
        assert r["verdict"] == "na"


def test_cli_block_exit_code(tmp_path, capsys):
    f = tmp_path / "04_marketing_copy.md"
    f.write_text("全网第一的减肥茶", encoding="utf-8")
    code = main([str(f), "--task", "marketing"])
    assert code == 1
    assert "[BLOCK]" in capsys.readouterr().out


# ---------- 规则 3：红线检索（注入假 checker，离线测闸门行为） ----------

def _stub(severity):
    def checker(doc_text, idea):
        return {"rule": "redline", "severity": severity,
                "hits": [f"rlXX 假品类 0.99"], "note": "测试桩"}
    return checker


def test_redline_block_finding_blocks():
    r = check_text(CLEAN_MARKETING, "marketing", redline_checker=_stub("block"))
    assert r["verdict"] == "block"
    assert any(f["rule"] == "redline" for f in r["findings"])


def test_redline_warn_finding_warns():
    r = check_text(CLEAN_MARKETING, "marketing", redline_checker=_stub("warn"))
    assert r["verdict"] == "warn"


def test_redline_skipped_note_honest():
    """checker=None（红线库未构建）时干净稿仍是 pass，但 note 要如实说跳过。"""
    r = check_text(CLEAN_MARKETING, "marketing", redline_checker=None)
    assert r["verdict"] == "pass"
    assert "跳过" in r["note"]
