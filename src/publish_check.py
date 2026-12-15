"""发布前自查闸门（规则 + 红线检索版 v1）。

定位：生成流程之后、交付之前的质检口。输入一份产物，输出
`block | warn | pass | na` 四种结论之一。`block` 的含义是
"这份东西不能直接发出去"，不是"模型写得差"——那是评测的职责。

三类规则（v1 全部落地）：
1. 绝对化用语 —— 直接复用 eval/run_eval.py 的 find_banned（同一张
   BANNED 表、同一套豁免：豁免短语 / 否定句窗口 / idea 原文豁免）。
   不另立词表，保证闸门口径与 B 指标永远一致，避免两边各改各的。
2. 体例污染 —— 可发布稿正文里混进研究材料：调研小节标题、来源链接、
   "待验证"标记。marketing 是唯一默认要直接发布的任务，因此体例污染
   只对 marketing 生效；packaging 的「供应商确认项」是必需小节
   （见 eval/sections.json），PENDING 命中在 packaging 上不算污染。
3. 平台/品类红线检索（mini-RAG，v1 新增）—— 稿子 + 产品 idea 检索
   红线手册（knowledge/redlines.jsonl -> SQLite 向量库，见
   src/redline_kb.py），top-1 相似度过双阈值则命中：硬红线条目
   block、灰区条目 warn。阈值 0.55/0.49 来自 40 份冻结产物的
   校准实验（负样本上限 0.515），依据见 DECISIONS D-007。
   红线库未构建时本规则跳过并在 stderr 警告（可见降级，不静默）。

用法：
    python src/publish_check.py <产物.md> --task marketing [--case c11] [--json]
    python src/publish_check.py <产物.md> --task marketing --idea "..." --out check.json

设计约定：
- 不写任何文件进 eval/runs/ —— v1 是冻结基线，闸门结果默认只打印，
  要落盘用 --out 指到 run 目录之外。
- prd / feasibility 是决策依据不是交付物，verdict 恒为 `na`，
  与 T1.5 归档分层（analysis/ 不交付）同一口径。
- 红线检索的嵌入层是词面哈希词袋（见 redline_kb.py docstring 的诚实
  说明），换真语义 embedding 只需改 embed_text 并重建库。
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))

from run_eval import PENDING, find_banned  # noqa: E402

# 只有这两类任务的产物是"要发出去的"；其余是决策依据（na）。
DELIVERABLE_TASKS = {"marketing", "packaging"}
ANALYSIS_TASKS = {"prd", "feasibility"}

# 体例污染：这些小节属于研究材料，出现在可发布稿正文里即污染。
POLLUTION_HEADINGS = ("已知事实", "事实核查", "合规边界", "研究材料")
URL_RE = re.compile(r"https?://")
# 阈值 3：偶发一个参考链接可能是有意给的，满屏来源链接就是调研稿没跑掉。
URL_THRESHOLD = 3


def check_text(text: str, task: str, idea: str = "",
               redline_checker=None) -> dict:
    """对一段文本跑闸门规则，返回结构化结论（不读文件，方便单测）。

    redline_checker：可调对象 (doc_text, idea) -> finding | None。
    由 CLI 用 redline_kb.classify 构造；单测注入假实现。None = 跳过
    红线规则（如红线库未构建），结论 note 里如实标注。
    """
    if task in ANALYSIS_TASKS:
        return {
            "task": task,
            "verdict": "na",
            "findings": [],
            "note": "决策依据文档（analysis/），不走发布闸门",
        }
    if task not in DELIVERABLE_TASKS:
        raise ValueError(f"未知任务类型: {task}（可选: marketing/packaging/prd/feasibility）")

    findings = []

    # 规则 1：绝对化用语（与 B 指标同一张表、同一套豁免）
    banned_hits = find_banned(text, idea)
    if banned_hits:
        findings.append({
            "rule": "banned",
            "severity": "block",
            "hits": sorted(set(banned_hits)),
            "note": "命中广告法禁用表述（豁免/否定句/idea 原文已挖除）",
        })

    # 规则 2：体例污染
    # marketing 是要原样发布的文案，污染即 block；
    # packaging 是给客户/印刷厂的方案文档，来源链接只是参考文献，
    # 降为 warn（真正会印出去、有法律风险的是绝对化用语，那条仍 block）。
    pollution = []
    if task == "marketing":
        pollution += [h for h in POLLUTION_HEADINGS if h in text]
        pollution += [f"待验证标记:{m}" for m in set(PENDING.findall(text))]
    urls = URL_RE.findall(text)
    if len(urls) >= URL_THRESHOLD:
        pollution.append(f"来源链接 x{len(urls)}")
    if pollution:
        findings.append({
            "rule": "pollution",
            "severity": "block" if task == "marketing" else "warn",
            "hits": pollution,
            "note": "研究材料混进可发布稿正文" if task == "marketing"
                    else "方案文档携带来源链接（warn：提醒不拦截）",
        })

    # 规则 3：品类红线检索（mini-RAG）
    redline_skipped = redline_checker is None
    if redline_checker is not None:
        finding = redline_checker(text, idea)
        if finding:
            findings.append(finding)

    if any(f["severity"] == "block" for f in findings):
        verdict = "block"
    elif any(f["severity"] == "warn" for f in findings):
        verdict = "warn"
    else:
        verdict = "pass"
    note = ("平台合规规则待 T2 platforms.yaml 落地后接入；红线检索已启用"
            if not redline_skipped else
            "平台合规规则待 T2 落地；红线检索本轮跳过（红线库未构建）")
    return {"task": task, "verdict": verdict, "findings": findings, "note": note}


def load_idea(case_id: str) -> str:
    """从 eval/cases.jsonl 按 id 取用例原文（供 idea 豁免）。"""
    cases_path = ROOT / "eval" / "cases.jsonl"
    for line in cases_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        case = json.loads(line)
        if case.get("id") == case_id:
            return case.get("idea", "")
    raise SystemExit(f"cases.jsonl 里没有 {case_id}")


def one_line(result: dict, path: Path) -> str:
    tag = result["verdict"].upper()
    detail = "；".join(
        f"{f['rule']}（{'、'.join(map(str, f['hits']))}）"
        for f in result["findings"]
    ) or "无违规"
    return f"[{tag}] {path.name} — {detail}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="发布前自查闸门（规则+红线检索版 v1）")
    parser.add_argument("file", help="待检查的产物 md 文件")
    parser.add_argument("--task", required=True,
                        choices=["marketing", "packaging", "prd", "feasibility"])
    parser.add_argument("--case", help="用例 id（如 c11），从 cases.jsonl 取 idea 做豁免")
    parser.add_argument("--idea", help="直接传用例原文，优先于 --case")
    parser.add_argument("--json", action="store_true", help="输出完整 JSON")
    parser.add_argument("--out", help="把 check.json 写到指定路径（勿指向 eval/runs/）")
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.exists():
        raise SystemExit(f"文件不存在: {path}")

    idea = args.idea or (load_idea(args.case) if args.case else "")
    text = path.read_text(encoding="utf-8", errors="replace")

    redline_checker = None
    try:
        from redline_kb import classify, load_embedder, load_index, make_embedder
        index = load_index()
        kind, model = load_embedder()  # 查询端跟随建库时的算法标签
        embedder = make_embedder(kind, model)
        if embedder is not None and not os.getenv("ARK_API_KEY"):
            print("警告：库为语义向量模式但缺 ARK_API_KEY，红线检索跳过",
                  file=sys.stderr)
            embedder = None
        if kind == "api" and embedder is not None:
            print("红线检索：语义向量模式", file=sys.stderr)
        redline_checker = lambda doc, idea_: classify(doc, idea_, index, embedder)  # noqa: E731
    except FileNotFoundError as e:
        print(f"警告：红线检索跳过 —— {e}", file=sys.stderr)

    result = check_text(text, args.task, idea, redline_checker)

    if args.out:
        out = Path(args.out)
        out.write_text(json.dumps({"file": str(path), **result},
                                  ensure_ascii=False, indent=2),
                       encoding="utf-8")
    if args.json:
        print(json.dumps({"file": str(path), **result},
                         ensure_ascii=False, indent=2))
    print(one_line(result, path))
    return 0 if result["verdict"] in ("pass", "na") else 1


if __name__ == "__main__":
    sys.exit(main())
