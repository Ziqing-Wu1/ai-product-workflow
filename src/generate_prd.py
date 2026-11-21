
import json
from pathlib import Path

from ai_client import generate_text
from skill_loader import load_skill

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "product.json"
OUTPUT_PATH = PROJECT_ROOT / "outputs" / "product_prd.md"


def main():
    # 1. 读取产品配置
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        product = json.load(file)

    # 2. 读取 PRD Skill
    prd_skill = load_skill("prd")

    # 3. 整理产品信息与生成要求
    product_info = json.dumps(
        product,
        ensure_ascii=False,
        indent=2,
    )

    system_prompt = f"""
你是一名资深产品经理，擅长编写清晰、可执行的产品需求文档（PRD）。

请遵循以下项目 Skill 规则：
{prd_skill}

必须遵守：
1. 使用中文，输出 Markdown 格式。
2. 严格区分已确认事实、待验证信息和你的建议。
3. 不要编造市场数据、用户访谈、销售数据或法规结论。
4. 缺少证据的内容标记为“待调研”或“待验证”。
5. 不要把尚未确定的品牌、价格、配色写成最终决定。
6. 文档要具体、实用，避免空泛套话。
"""

    user_prompt = f"""
请根据以下产品配置，生成一份可以继续完善和执行的产品需求文档。

产品配置 JSON：
{product_info}

请至少包含以下章节：
# 产品需求文档（PRD）
1. 项目概述
2. 目标用户与使用场景
3. 产品定位与核心卖点
4. 产品规格与已确认事实
5. 核心需求与用户体验
6. 包装及交付要求
7. 风险、合规与待验证事项
8. 待决策清单
9. 验收标准

对于茶产品，请特别关注净含量、配料或产品信息标识、
保质期、储存条件、食品合规等需要进一步确认的事项。
不要在没有证据时断言产品已经满足合规要求。
"""

    # 4. 调用 AI 生成 PRD
    print("正在调用 AI 生成 PRD，请稍候……")
    prd_content = generate_text(system_prompt, user_prompt)

    # 5. 保存生成结果
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(prd_content + "\n", encoding="utf-8")

    print("\nPRD 生成成功！")
    print(f"保存位置：{OUTPUT_PATH}")
    print("\n内容预览：\n")
    print(prd_content[:1500])


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f"\n执行失败：{error}")
