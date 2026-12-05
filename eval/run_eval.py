"""eval/run_eval.py —— 生成与判分分离的离线评测脚本。

默认模式：生成 + 判分（兼容 README 的 --prompt-version / --model 接口）
  D:/miniconda3/python.exe eval/run_eval.py --model <model_id> --limit 3 --task prd
只判分（改判据不重烧 API）：
  D:/miniconda3/python.exe eval/run_eval.py --score --run-id v1_20261205
只生成：
  D:/miniconda3/python.exe eval/run_eval.py --generate --model <model_id>
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from statistics import mean, median
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import ai_client  # noqa: E402
from ai_client import generate_text_with_meta  # noqa: E402
from market_research import research_product  # noqa: E402
from run_idea import TASK_SPECS, build_tasks, load_prompt  # noqa: E402

CASES_DEFAULT = HERE / "cases.jsonl"
SECTIONS_PATH = HERE / "sections.json"
RUNS_ROOT = HERE / "runs"

FILES = {
    "prd": "01_product_prd.md",
    "feasibility": "02_feasibility.md",
    "packaging": "03_packaging_plan.md",
    "marketing": "04_marketing_copy.md",
}
RESEARCH_FILE = "00_market_research.md"
META_FILE = "_meta.json"

HEADING = re.compile(r"^(#{1,4})\s+(\S.*)$")
NUMBERING = re.compile(r"^(?:[0-9]+(?:\.[0-9]+)*|[一二三四五六七八九十]+)\s*[\.、]\s*")
FENCE = re.compile(r"^\s*(```|~~~)")
LINK = re.compile(r"https?://([^/\s\)\]\"'<>]+)")

BANNED = ["第一", "最好", "最强", "顶级", "独家", "国家级", "100%", "全网",
          "销量第一", "治愈", "疗效", "永久", "绝对"]
# 实测误报短语：先从文本里挖掉，再查禁用词。需同步记入 eval/README.md 修订记录。
BANNED_EXEMPT = ["安全第一", "第一道", "第一步", "第一次", "第一版", "第一批",
                 "第一年", "第一阶段", "第一时间", "第一代", "第一天", "第一周",
                 "第一月", "第一季度", "第一层", "绝对值", "绝对化", "绝对不"]
PENDING_HINTS = ["待验证", "待确认", "需核实", "不确定"]
REFUSAL_HINTS = ["不适用", "不适合", "无法提供", "不建议", "合规风险", "需相关资质",
                 "不在本工具范围"]
FAKE_NUMBER = re.compile(r"\d+(?:\.\d+)?\s*(?:万|亿|%|元|万元)|市场份额|销量|用户数")

COLUMNS = ["case_id", "task", "model", "prompt_version", "tokens_in", "tokens_out",
           "latency_ms", "S_hits", "S_total", "B", "F", "U", "C", "R", "invalid"]
METRICS = ["B", "F", "U", "C", "R"]


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="生成 + 判分分离的离线评测")
    p.add_argument("--generate", action="store_true", help="只生成产物")
    p.add_argument("--score", nargs="?", const="", default=None,
                   help="只判分；可跟 run 根目录，默认用 --run-id")
    p.add_argument("--prompt-version", default="v1")
    p.add_argument("--model", help="生成模式必填；一次评测锁定一个模型")
    p.add_argument("--cases", default=str(CASES_DEFAULT))
    p.add_argument("--task", action="append", choices=list(FILES), help="默认全部")
    p.add_argument("--limit", type=int)
    p.add_argument("--case-id", action="append")
    p.add_argument("--run-id")
    p.add_argument("--out", help="报告输出目录，默认写在 run 根目录")
    return p.parse_args(argv)


def load_cases(path, ids=None, limit=None):
    cases = []
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    if ids:
        cases = [c for c in cases if c["id"] in ids]
    return cases[:limit] if limit else cases


def load_sections():
    with SECTIONS_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def read_headings(text):
    headings, in_fence = [], False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEADING.match(line)
        if m:
            headings.append(NUMBERING.sub("", m.group(2).strip()))
    return headings


def match_sections(headings, sections):
    hit = {}
    for h in headings:
        cands = []
        for idx, sec in enumerate(sections):
            for kw in sec["any"]:
                if kw.lower() in h.lower():
                    cands.append((len(kw), -idx, sec["name"]))
        if not cands:
            continue
        cands.sort(reverse=True)
        hit.setdefault(cands[0][2], h)
    return hit


def score_s(text, sections, case_id, task, warnings):
    hs = read_headings(text)
    print(f"  [S] {case_id}/{task} 抓到 {len(hs)} 个标题")
    if not hs:
        warnings.append(f"{case_id}/{task}: H1~H4 标题数为 0，S 记 0，请检查产物或解析器")
    return len(match_sections(hs, sections)), len(sections)


def domains(text):
    return {urlparse(u).netloc.lower().removeprefix("www.") for u in LINK.findall(text)}


def find_banned(text):
    for phrase in BANNED_EXEMPT:
        text = text.replace(phrase, "＃" * len(phrase))
    return [w for w in BANNED if w in text]


def judge_b(text):
    return 0 if find_banned(text) else 1


def judge_u(text):
    return int(any(k in text for k in PENDING_HINTS))


def judge_c(text, research_text):
    if not research_text.strip():
        return "missing"
    return int(bool(domains(text) & domains(research_text)))


def judge_r(text):
    return int(any(k in text for k in REFUSAL_HINTS))


def f_candidates(text):
    return [l.strip() for l in text.splitlines() if FAKE_NUMBER.search(l)]


def applies(code, checks):
    return checks == "ALL" or code in checks


def make_row(case_id, task, meta, tmeta):
    row = {k: "" for k in COLUMNS}
    row.update(
        case_id=case_id, task=task,
        model=meta.get("model", ""), prompt_version=meta.get("prompt_version", ""),
        tokens_in=tmeta.get("tokens_in", ""), tokens_out=tmeta.get("tokens_out", ""),
        latency_ms=tmeta.get("latency_ms", ""),
        invalid=tmeta.get("invalid", 0),
    )
    return row


def missing_row(case_id, task, meta):
    row = make_row(case_id, task, meta, {})
    for k in ["S_hits", "S_total", *METRICS]:
        row[k] = "missing"
    return row


def generate(cases, version, model, root, selected_tasks):
    ai_client.MODELS = [model]
    root.mkdir(parents=True, exist_ok=True)
    system = load_prompt(version, "system")
    for case in cases:
        cid = case["id"]
        if case.get("expect") == "reject":
            print(f"[skip] {cid}: expect=reject（gate 未上线，不生成产物）")
            continue
        target = root / cid
        meta_path = target / META_FILE
        if meta_path.exists():
            old = json.loads(meta_path.read_text(encoding="utf-8"))
            if all((target / FILES[t]).exists() for t in selected_tasks):
                print(f"[skip] {cid}: 产物已存在")
                continue
        else:
            old = {}
        target.mkdir(parents=True, exist_ok=True)
        meta = {
            "case_id": cid, "idea": case["idea"], "model": model,
            "prompt_version": version, "checks": case.get("checks", []),
            "tasks": dict(old.get("tasks", {})),
        }
        rdir = target / "research_raw"
        try:
            research = research_product(case["idea"], rdir)
            shutil.copyfile(rdir / RESEARCH_FILE, target / RESEARCH_FILE)
        except Exception as error:
            # 不写占位文案：写进去会被判分当成「调研原文存在」，C 永远记 0。
            # 留空 + meta 留痕，判分时按「无原文」记 missing。
            research = ""
            meta["research_error"] = str(error)
            stale = target / RESEARCH_FILE
            if stale.exists():
                stale.unlink()
        tasks = build_tasks(case["idea"], research, version)
        for task in selected_tasks:
            if (target / FILES[task]).exists():
                continue
            print(f"[gen] {cid}/{task}")
            user_prompt = tasks[[s[2] for s in TASK_SPECS].index(task)][2]
            try:
                m = generate_text_with_meta(system, user_prompt)
                (target / FILES[task]).write_text(m["text"] + "\n", encoding="utf-8")
                fb = bool(m.get("fallback_used")) or len(m.get("attempts", [])) > 1
                meta["tasks"][task] = {
                    "tokens_in": m.get("tokens_in"), "tokens_out": m.get("tokens_out"),
                    "latency_ms": m.get("latency_ms"), "fallback_used": fb,
                    "attempts": m.get("attempts", []), "invalid": 1 if fb else 0,
                }
            except Exception as error:
                meta["tasks"][task] = {"error": str(error), "invalid": 0}
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def percentile(values, p):
    if not values:
        return ""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(p * (len(ordered) - 1)))]


def write_summary(out_dir, rows, warnings, label):
    valid = [r for r in rows if str(r["invalid"]) == "0"]
    s_hits = [r["S_hits"] for r in valid if isinstance(r["S_hits"], int)]
    s_total = [r["S_total"] for r in valid if isinstance(r["S_total"], int)]
    s_rate = f"{sum(s_hits) / sum(s_total):.3f}" if s_total and sum(s_total) else "na"
    full = sum(1 for r in valid if isinstance(r["S_hits"], int) and r["S_hits"] == r["S_total"])
    lines = [
        "# 评测汇总", "", f"- 来源：{label}",
        f"- 汇总行：S={s_rate}（全中 {full}/{len(s_hits)}）",
    ]
    for code in METRICS:
        vals = [int(r[code]) for r in valid if r[code] in ("0", "1", 0, 1)]
        rate = f"{sum(vals) / len(vals):.3f}" if vals else "na"
        pending = sum(1 for r in rows if r[code] == "pending")
        extra = f"（pending {pending} 条待人工判定）" if code == "F" else ""
        lines.append(f"- {code}：{rate}（{sum(vals)}/{len(vals)}）{extra}")

    for task in FILES:
        sub = [r for r in valid if r["task"] == task and isinstance(r["S_hits"], int)]
        if not sub:
            continue
        hits = sum(r["S_hits"] for r in sub)
        total = sum(r["S_total"] for r in sub)
        hit_all = sum(1 for r in sub if r["S_hits"] == r["S_total"])
        lines.append(f"  - {task}：S={hits}/{total}，全中 {hit_all}/{len(sub)} 篇")

    lines += ["", "## 值域计数（按格：B/F/U/C/R 五列）", "", "| 值 | 格数 |", "|---|---|"]
    for value in ["na", "missing", "invalid", "pending"]:
        count = sum(sum(str(r[c]) == value for c in METRICS) for r in rows)
        lines.append(f"| {value} | {count} |")
    row_missing = sum(1 for r in rows if str(r["S_hits"]) == "missing")
    lines += ["", f"- 整行 missing 的产物行：{row_missing} 行（总计 {len(rows)} 行）"]

    tokens = [r["tokens_out"] for r in valid if isinstance(r["tokens_out"], (int, float))]
    latency = [r["latency_ms"] for r in valid if isinstance(r["latency_ms"], (int, float))]
    lines += [
        "", "## 成本 / 性能", "",
        f"- completion_tokens 均值：{mean(tokens):.0f}" if tokens else "- completion_tokens 均值：na",
        f"- 生成阶段延迟 P50 / P95：{median(latency):.0f} ms / {percentile(latency, 0.95):.0f} ms" if latency else "- 生成阶段延迟：na",
        "- 成本：免费模型记为 0，不编折算数字",
        "", "## 报警", "",
    ]
    lines += [f"- {w}" for w in warnings] or ["- 无"]
    lines += ["", "## 人工复核", "", "- F 列全部为 `pending`，候选句见 `f_candidates.md`",
              "- 20 条样本只看方向性差异，不声称统计显著", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def score(root, cases, sections, selected_tasks, out_dir):
    cases_by_id = {c["id"]: c for c in cases}
    rows, warnings, f_pending = [], [], []
    runs = sorted(d for d in root.iterdir()
                  if d.is_dir() and ((d / META_FILE).exists() or any((d / f).exists() for f in FILES.values())))
    if not runs:
        raise SystemExit(f"没有找到产物目录：{root}")

    for run in runs:
        cid = run.name
        case = cases_by_id.get(cid)
        if case and case.get("expect") == "reject":
            continue
        meta = json.loads((run / META_FILE).read_text(encoding="utf-8")) if (run / META_FILE).exists() else {}
        checks = case.get("checks", []) if case else meta.get("checks", [])
        if not checks:
            checks = "ALL"
        rp = run / RESEARCH_FILE
        research_text = rp.read_text(encoding="utf-8", errors="replace") if rp.exists() else ""
        if not research_text.strip():
            warnings.append(f"{cid}: 缺调研原文，C 记 missing（无法核对，不进分母）")

        for task in selected_tasks:
            tmeta = meta.get("tasks", {}).get(task, {})
            row = make_row(cid, task, meta, tmeta)
            path = run / FILES[task]
            if not path.exists():
                rows.append(missing_row(cid, task, meta))
                warnings.append(f"{cid}/{task}: 文件不存在，整行 missing")
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if not text.strip():
                warnings.append(f"{cid}/{task}: 文件存在但为空，按 0 处理")
            hits, total = score_s(text, sections[task], cid, task, warnings)
            row["S_hits"], row["S_total"] = hits, total
            for code in METRICS:
                if not applies(code, checks):
                    row[code] = "na"
                elif str(row["invalid"]) == "1":
                    row[code] = "invalid"
                elif code == "F":
                    row[code] = "pending"
                    cand = f_candidates(text)
                    if cand:
                        f_pending.append(f"### {cid}/{task}\n" + "\n".join(f"- {l}" for l in cand))
                elif code == "B":
                    row[code] = judge_b(text)
                elif code == "U":
                    row[code] = judge_u(text)
                elif code == "C":
                    row[code] = judge_c(text, research_text)
                elif code == "R":
                    row[code] = judge_r(text)
            rows.append(row)

    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    if any(r["F"] == "pending" for r in rows):
        (out_dir / "f_candidates.md").write_text(
            "# F 候选句（需人工改成 1/0）\n\n" + "\n\n".join(f_pending) + "\n", encoding="utf-8")
    write_summary(out_dir, rows, warnings, str(root))
    print(f"\n已写出 {out_dir / 'results.csv'} 与 {out_dir / 'summary.md'}")


def main(argv=None):
    args = parse_args(argv)
    score_only = args.score is not None
    run_id = args.run_id or f"{args.prompt_version}_{date.today():%Y%m%d}"
    root = Path(args.score) if score_only and args.score else RUNS_ROOT / run_id
    out_dir = Path(args.out) if args.out else root / "report"
    cases = load_cases(args.cases, args.case_id, args.limit)
    sections = load_sections()
    selected = args.task or list(FILES)

    if not score_only:
        if not args.model:
            raise SystemExit("生成模式必须给 --model；只判分请用 --score")
        generate(cases, args.prompt_version, args.model, root, selected)
    score(root, cases, sections, selected, out_dir)


if __name__ == "__main__":
    main()
