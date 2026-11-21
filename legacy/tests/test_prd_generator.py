
import unittest

from src.prd_generator import (
    generate_prd,
    get_category_requirements,
)


class TestPrdGenerator(unittest.TestCase):

    def setUp(self):
        """准备一份测试用的产品资料。"""
        self.product = {
            "project_name": "大红袍三味品鉴装",
            "product_category": "tea",
            "status": "draft",
            "confirmed_facts": {
                "sample_box_sachets": 9,
                "grams_per_sachet": 8,
                "total_net_weight_g": 72,
                "regular_pack_weight_g": 250,
            },
            "pending_decisions": [
                "试饮装售价",
                "品牌名是否最终确定",
                "目标用户年龄范围",
                "主视觉配色",
            ],
        }

    def test_prd_contains_project_name(self):
        """PRD 应包含项目名称。"""
        content = generate_prd(self.product)

        self.assertIn("大红袍三味品鉴装", content)

    def test_prd_contains_confirmed_facts(self):
        """PRD 应包含已确认的产品规格。"""
        content = generate_prd(self.product)

        self.assertIn("sample_box_sachets：9", content)
        self.assertIn("grams_per_sachet：8", content)
        self.assertIn("total_net_weight_g：72", content)
        self.assertIn("regular_pack_weight_g：250", content)

    def test_prd_contains_pending_decisions(self):
        """PRD 应列出尚未确定的事项。"""
        content = generate_prd(self.product)

        self.assertIn("试饮装售价", content)
        self.assertIn("品牌名是否最终确定", content)
        self.assertIn("目标用户年龄范围", content)
        self.assertIn("主视觉配色", content)

    def test_prd_does_not_treat_unconfirmed_info_as_fact(self):
        """尚未确认的信息不能直接写成已确定事实。"""
        content = generate_prd(self.product)

        self.assertIn("待调研", content)
        self.assertIn("待验证", content)
        self.assertIn("待评估", content)

    def test_prd_contains_acceptance_criteria(self):
        """PRD 应包含验收标准。"""
        content = generate_prd(self.product)

        self.assertIn("验收标准", content)
        self.assertIn("产品规格有明确记录", content)
        self.assertIn("风险与待确认事项已记录", content)

    def test_tea_requirements(self):
        """茶产品应包含净含量和保质期检查要求。"""
        requirements = get_category_requirements("tea")

        self.assertTrue(
            any("净含量" in item for item in requirements)
        )
        self.assertTrue(
            any("保质期" in item for item in requirements)
        )

    def test_car_accessory_requirements(self):
        """汽车用品应包含安装方式和驾驶视线检查要求。"""
        requirements = get_category_requirements("car_accessory")

        self.assertTrue(
            any("安装方式" in item for item in requirements)
        )
        self.assertTrue(
            any("驾驶视线" in item for item in requirements)
        )

    def test_unknown_category_uses_general_requirements(self):
        """未知产品类别应使用通用检查要求。"""
        requirements = get_category_requirements("unknown_category")
        general_requirements = get_category_requirements("general")

        self.assertEqual(requirements, general_requirements)


if __name__ == "__main__":
    unittest.main()
