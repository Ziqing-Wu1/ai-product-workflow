
import json
from pathlib import Path

from ai_client import generate_text
from skill_loader import load_skill

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "product.json"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

TASKS = [
    {
        "filename": "01_product_prd.md",
        "title": "产品需求文档（PRD）",
        "skill": "prd",
        "requirements": """
请生成一份可执行的产品需求文档，包含：
1. 项目概述与产品定位
2. 目标用户与使用场景
3. 产品规格和核心需求
4. 用户体验与包装要求
5. 风险、合规和待验证事项
6. 待决策清单
7. 验收标准
""",
    },
    {
        "filename": "02_feasibility.md",
        "title": "产品可行性分析",
        "skill": "market_research",
        "requirements": """
请从用户需求、竞争情况、产品差异化、生产与供应链、
营销渠道、成本与定价风险几个方面分析可行性。
输出：初步判断、支持理由、主要风险、需要收集的证据、
低成本验证方案和下一步行动。
不要编造市场规模、销量、竞品价格或用户调查结果。
没有证据的结论必须标记为“待验证”。
""",
    },
    {
        "filename": "03_packaging_plan.md",
        "title": "产品包装方案",
        "skill": "marketing",
        "requirements": """
请给出两个有区别的包装方向，说明：
1. 设计主题与目标用户
2. 颜色、材质、结构和视觉元素建议
3. 包装信息层级与文案建议
4. 成本控制思路
5. 需要向供应商确认的规格与报价
6. 可用于后续图片生成的中文提示词
区分已知规格和设计建议，不要编造供应商报价。
""",
    },
    {
        "filename": "04_marketing_copy.md",
        "title": "平台营销文案",
        "skill": "marketing",
        "requirements": """
请分别为小红书和微信公众号生成营销内容。
小红书包含标题、正文、话题标签和配图建议；
微信公众号包含标题、摘要、正文结构和行动引导。
语言自然、具体，避免夸大宣传、虚构用户评价、
未经证实的产地或功效承诺。
对未确认的品牌、价格等信息使用待确认标记。
""",
    },
]


def main():
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        product = json.load(file)

    product_info = json.dumps(
        product,
        ensure_ascii=False,
        indent=2,
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for index, task in enumerate(TASKS, start=1):
        output_path = OUTPUT_DIR / task["filename"]

        print(f"\n[{index}/{len(TASKS)}] 正在生成：{task['title']}")

        skill = load_skill(task["skill"])

        system_prompt = f"""
你是一名专业的 AI 产品孵化顾问。
请遵循以下 Skill 规则：
{skill}

通用要求：
- 使用中文和清晰的 Markdown 结构。
- 区分已确认事实、建议、假设和待验证信息。
- 不要编造数据、来源、用户访谈或供应商报价。
- 缺少证据时明确说明，不要把猜测写成事实。
- 输出应具体、可执行，减少空泛套话。
"""

        user_prompt = f"""
请为以下产品完成任务。

产品配置：
{product_info}

本次任务：{task['title']}

具体要求：
{task['requirements']}

请直接输出完整文档，使用 Markdown 格式。
"""

        try:
            content = generate_text(system_prompt, user_prompt)
            output_path.write_text(content + "\n", encoding="utf-8")
            print(f"已保存：outputs/{task['filename']}")

        except (RuntimeError, OSError, ValueError) as error:
            print(f"本项生成失败：{error}")
            print("保留已成功生成的文档，修复问题后可再次运行。")
            return

    print("\n全链路生成完成！")
    print(f"文档目录：{OUTPUT_DIR}")


if __name__ == "__main__":
    main()
