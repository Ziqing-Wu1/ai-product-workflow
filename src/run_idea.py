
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


def safe_name(name: str) -> str:
    """生成适用于 Windows 文件夹名称的安全名称。"""
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = name.strip(" .")
    return name[:50] or "未命名产品"


def build_tasks(idea: str, research: str) -> list:
    """构建四个 AI 文档生成任务。"""
    common = f"""
产品创意：{idea}

联网市场调研资料：
{research}

请遵循以下原则：
1. 使用中文和 Markdown。
2. 区分已知事实、合理推断和待验证事项。
3. 市场信息尽量标注对应的来源网址。
4. 不得编造市场规模、销量、价格、调查数据或供应商报价。
5. 如果资料不足，请明确说明，不要把推测写成事实。
"""

    return [
        (
            "01_product_prd.md",
            "产品需求文档（PRD）",
            common + """
请生成一份结构完整、具体可执行的产品需求文档，至少包含：
1. 产品概述与核心定位
2. 目标用户及其需求
3. 用户痛点与使用场景
4. 核心功能或产品特性
5. 产品规格与关键要求
6. 用户使用流程
7. 差异化优势
8. 成功指标
9. 风险与待验证事项
不要擅自把未确认的规格和价格写成既定事实。
""",
        ),
        (
            "02_feasibility.md",
            "产品可行性分析",
            common + """
请评估这个产品的可行性，至少包含：
1. 市场需求及证据
2. 目标用户与购买动机
3. 竞品及替代方案
4. 产品差异化机会
5. 成本、定价和盈利模式的分析框架
6. 生产、供应链或技术实现难点
7. 营销和销售渠道
8. 主要风险
9. 低成本验证方案
10. 最终建议：建议尝试、需要验证后再尝试，或暂不建议
没有可靠数据时，不要编造具体利润或市场份额。
""",
        ),
        (
            "03_packaging_plan.md",
            "产品包装方案",
            common + """
请设计两个有明显区别的包装方向，至少包含：
1. 每个方向的设计主题和目标用户
2. 颜色、材质、结构和视觉元素
3. 包装信息层级与文案建议
4. 开箱体验与差异化亮点
5. 成本控制思路
6. 需要向供应商确认的规格、起订量和报价
7. 可用于后续 AI 图片生成的中文提示词
不要编造供应商报价。对不确定的包装规格作出明确标记。
""",
        ),
        (
            "04_marketing_copy.md",
            "平台营销文案",
            common + """
请生成适用于以下渠道的营销内容：
1. 小红书：标题、正文、话题标签
2. 微信公众号：文章标题、开头、正文大纲
3. 电商商品页：商品标题、卖点、详情页结构
4. 短视频：30 秒视频脚本
5. 面向目标用户的核心宣传语
文案应具体、自然，避免空洞口号。
不得使用未经证实的功效、销量、用户评价或绝对化宣传。
""",
        ),
    ]


def run_workflow(idea: str) -> dict:
    """运行完整产品孵化工作流，返回可供 API 使用的结果。"""
    idea = idea.strip()

    if not idea:
        raise ValueError("产品创意不能为空")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = OUTPUT_ROOT / f"{safe_name(idea)}_{timestamp}"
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
    tasks = build_tasks(idea, research)
    success_count = 0

    for filename, title, user_prompt in tasks:
        output_path = output_dir / filename

        system_prompt = """
你是一名专业的产品经理和产品孵化顾问。
请根据产品创意和市场调研资料，生成结构清晰、具体可执行的中文 Markdown 文档。

要求：
- 优先使用提供的调研资料。
- 明确区分事实、推断和待验证事项。
- 不得虚构数据或来源。
- 直接输出文档正文，不要输出与任务无关的说明。
"""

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
