
def validate_product(product):
    """根据产品类别检查资料，返回错误列表和提醒列表。"""

    errors = []
    warnings = []

    # 检查通用必填信息
    if not product.get("project_name"):
        errors.append("项目名称不能为空")

    category = product.get("product_category")

    if not category:
        errors.append("产品类别不能为空")

    facts = product.get("confirmed_facts", {})

    if not isinstance(facts, dict):
        errors.append("confirmed_facts 必须是字典格式")
        facts = {}

    # 茶产品专属检查
    if category == "tea":
        sachets = facts.get("sample_box_sachets")
        grams = facts.get("grams_per_sachet")
        total_weight = facts.get("total_net_weight_g")

        if sachets is None or grams is None or total_weight is None:
            warnings.append("茶产品规格不完整，无法检查总重量")
        elif not all(
            isinstance(value, (int, float)) and not isinstance(value, bool)
            for value in (sachets, grams, total_weight)
        ):
            errors.append("茶产品重量和小袋数量必须使用数字")
        elif sachets <= 0 or grams <= 0 or total_weight <= 0:
            errors.append("茶产品重量和小袋数量必须大于 0")
        elif sachets * grams != total_weight:
            errors.append(
                f"重量不一致：{sachets} 泡 × {grams} 克 = "
                f"{sachets * grams} 克，但总净重为 {total_weight} 克"
            )

    # 汽车用品专属检查
    elif category == "car_accessory":
        required_fields = {
            "product_material": "产品材质",
            "product_size": "产品尺寸"
        }

        for key, label in required_fields.items():
            value = facts.get(key)

            if value is None or value == "" or value == "待确认":
                warnings.append(f"汽车用品的{label}尚未确认")

    # 通用产品检查
    elif category == "general":
        if not facts:
            warnings.append("尚未填写产品规格资料")

    # 未知类别提示
    elif category:
        warnings.append(
            f"暂未配置“{category}”的专属检查规则，将使用通用检查"
        )

    # 检查待确认事项
    pending = product.get("pending_decisions", [])

    if not isinstance(pending, list):
        errors.append("pending_decisions 必须是列表格式")
    elif pending:
        warnings.append(f"还有 {len(pending)} 项信息待确认")

    return errors, warnings
