
import re
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_client import generate_text
from market_research import research_product

OUTPUT_ROOT = PROJECT_ROOT / "outputs" / "idea_runs"

# 每个任务三项：输出文件名、文档标题、对应 prompt 文件名（prompts/{version}/{文件名}.md）
TASK_SPECS = [
    ("01_product_prd.md", "产品需求文档（PRD）", "prd"),
    ("02_feasibility.md", "产品可行性分析", "feasibility"),
    ("03_packaging_plan.md", "产品包装方案", "packaging"),
    ("04_marketing_copy.md", "平台营销文案", "marketing"),
]


def safe_name(name: str) -> str:
    """生成适用于 Windows 文件夹名称的安全名称。"""
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = name.strip(" .")
    return name[:50] or "未命名产品"

def load_prompt(version: str, name: str) -> str:
    """读取 prompts/{version}/{name}.md，返回剥掉 front matter 之后的正文。"""
    path = PROJECT_ROOT / "prompts" / version / f"{name}.md"

    if not path.exists():
        raise FileNotFoundError(f"找不到 prompt 文件：{path}")

    lines = path.read_text(encoding="utf-8").splitlines()

    marks = 0      # 已经遇到几条分隔线
    cut = 0        # 正文从第几行开始（默认从头开始）
    for i, line in enumerate(lines):
        if line.strip() == "---":
            marks += 1
            if marks == 2:
                cut = i + 1
                break

    body = "\n".join(lines[cut:]).strip()

    if not body:
        raise ValueError(f"prompt 正文为空：{path}")

    return body


def build_tasks(idea: str, research: str, version: str = "v1") -> list:
    """构建四个 AI 文档生成任务。"""
    common = load_prompt(version, "_common")
    common = common.replace("{{idea}}", idea).replace("{{research}}", research)

    tasks = []
    for filename, title, prompt_name in TASK_SPECS:
        tasks.append(
            (filename, title, common + "\n\n" + load_prompt(version, prompt_name))
        )

    return tasks


def run_workflow(idea: str, prompt_version: str = "v1") -> dict:
    """运行完整产品孵化工作流，返回可供 API 使用的结果。"""
    idea = idea.strip()

    if not idea:
        raise ValueError("产品创意不能为空")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = OUTPUT_ROOT / f"{safe_name(idea)}_{prompt_version}_{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=True)

    research_ok = True
    failed_tasks = []

    # 第一步：联网市场调研
    try:
        research = research_product(idea, output_dir)
        research = research or ""
    except Exception as error:
        research_ok = False
        research = (
            "本次联网调研未能成功。"
            "请勿编造市场数据、网页来源或用户调查结果。"
            "相关结论应标注为待验证。"
        )
        (output_dir / "00_market_research.md").write_text(
            f"# {idea}：联网市场调研\n\n"
            f"调研失败：{error}\n\n"
            "本次报告不能作为已完成的联网调研证据。\n",
            encoding="utf-8",
        )

    # 第二步：生成四份文档
    tasks = build_tasks(idea, research, prompt_version)
    system_prompt = load_prompt(prompt_version, "system")
    success_count = 0

    for filename, title, user_prompt in tasks:
        output_path = output_dir / filename

        try:
            content = generate_text(system_prompt, user_prompt)

            if not content or not content.strip():
                raise RuntimeError("模型返回了空文本")

            output_path.write_text(
                content.strip() + "\n",
                encoding="utf-8",
            )
            success_count += 1

        except Exception as error:
            failed_tasks.append({
                "file": filename,
                "title": title,
                "error": str(error),
            })

    # 第三步：写入运行摘要
    summary_path = output_dir / "README.md"

    summary = [
        f"# {idea}：本次运行摘要",
        "",
        f"- 运行时间：{timestamp}",
        f"- 提示词版本：{prompt_version}",
        f"- 市场调研：{'成功' if research_ok else '失败，结果需验证'}",
        f"- 成功生成文档：{success_count}/4",
        "",
        "## 输出文件",
        "",
        "- `00_market_research.md`：联网调研资料",
        "- `01_product_prd.md`：产品需求文档",
        "- `02_feasibility.md`：产品可行性分析",
        "- `03_packaging_plan.md`：产品包装方案",
        "- `04_marketing_copy.md`：平台营销文案",
        "",
    ]

    if failed_tasks:
        summary.extend(["## 失败任务", ""])
        for task in failed_tasks:
            summary.append(
                f"- `{task['file']}`：{task['error']}"
            )
        summary.append("")
    else:
        summary.extend(["四份生成任务均已完成。", ""])

    summary_path.write_text("\n".join(summary), encoding="utf-8")

    filenames = [
        "00_market_research.md",
        "01_product_prd.md",
        "02_feasibility.md",
        "03_packaging_plan.md",
        "04_marketing_copy.md",
        "README.md",
    ]

    return {
        "idea": idea,
        "status": (
            "success"
            if research_ok and not failed_tasks and success_count == 4
            else "partial"
        ),
        "research_success": research_ok,
        "success_count": success_count,
        "total_count": 4,
        "output_dir": str(output_dir),
        "summary_file": str(summary_path),
        "files": [
            str(output_dir / filename)
            for filename in filenames
            if (output_dir / filename).exists()
        ],
        "failed_tasks": failed_tasks,
    }


def main():
    """保留原来的命令行使用方式。"""
    idea = input("请输入你想孵化的产品创意：").strip()

    try:
        result = run_workflow(idea)
    except ValueError as error:
        print(error)
        return

    print(f"\n工作流状态：{result['status']}")
    print(f"文档生成：{result['success_count']}/{result['total_count']}")
    print(f"结果目录：{result['output_dir']}")
    print(f"运行摘要：{result['summary_file']}")

    if result["failed_tasks"]:
        print("部分任务失败，请查看运行摘要。")


if __name__ == "__main__":
    main()
