
from pathlib import Path

from src.skill_loader import load_skill


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def get_category_requirements(category):
    """根据产品类别返回对应的需求检查项目。"""

    requirements = {
        "tea": [
            "确认产品净含量和包装规格",
            "核对产品配料与标签信息",
            "确认保质期及储存条件",
            "核实产地、供应链和相关宣传依据",
        ],
        "car_accessory": [
            "确认产品材质和尺寸",
            "明确安装方式与适配范围",
            "检查气味、耐用性和使用风险",
            "评估是否影响驾驶视线或操作",
        ],
        "general": [
            "明确产品用途和使用场景",
            "明确目标用户及其主要需求",
            "确认产品规格、预算和成本约束",
            "记录潜在风险和待确认事项",
        ],
    }

    return requirements.get(
        category,
        requirements["general"]
    )



def generate_prd(product):
    """根据产品配置生成 PRD 初稿。"""

    project_name = product.get("project_name", "未命名项目")
    category = product.get("product_category", "未填写")
    requirements = get_category_requirements(category)
    facts = product.get("confirmed_facts", {})
    pending = product.get("pending_decisions", [])

    skill_content = load_skill("prd")

    lines = [
        f"# 产品需求文档（PRD）：{project_name}",
        "",
        "## 1. 文档说明",
        "",
        "- 文档版本：V0.1",
        "- 文档状态：初稿，待确认",
        "- 生成方式：根据产品配置和 PRD Skill 模板生成",
        "",
        "## 2. 产品基本信息",
        "",
        f"- 产品名称：{project_name}",
        f"- 产品类别：{category}",
        "",
        "## 3. 已确认的产品资料",
        "",
    ]

    if facts:
        for key, value in facts.items():
            lines.append(f"- {key}：{value}")
    else:
        lines.append("- 暂无已确认的产品规格资料")

    lines.extend([
        "",
       
	"## 4. 需求与方案",
	"",
	"以下内容需要结合市场调研和用户需求进一步确认。",
	"",
	"- 目标用户：待调研",
	"- 用户痛点：待调研",
	"- 核心卖点：待验证",
	"- 产品功能与体验：待设计",
	"- 成本与定价：待评估",
	"",
	"## 5. 产品类别专项检查",
	"",
	"以下是该类别需要核实的事项，不代表已经完成核实。",
	"",
	*[f"- [ ] {item}" for item in requirements],
	"",

        "## 6. 待确认事项",
        "",
    ])

    if pending:
        for item in pending:
            lines.append(f"- [ ] {item}")
    else:
        lines.append("- [ ] 暂无记录，但仍需人工检查资料完整性")

    lines.extend([
        "",
        "## 7. 验收标准",
        "",
        "- [ ] 已确认产品名称和产品类别",
        "- [ ] 产品规格有明确记录",
        "- [ ] 目标用户和用户需求有依据",
        "- [ ] 定价与成本经过评估",
        "- [ ] 风险与待确认事项已记录",
        "",
        "## 8. PRD Skill 规则",
        "",
        skill_content.strip(),
        "",
        "---",
        "",
        "注意：本文件是规则驱动的 PRD 初稿，不代表已经完成市场调研或可行性验证。",
        "",
    ])

    return "\n".join(lines)


def save_prd(content):
    """保存 PRD 文件。"""

    output_dir = PROJECT_ROOT / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "product_prd.md"
    output_path.write_text(content, encoding="utf-8")

    return output_path
