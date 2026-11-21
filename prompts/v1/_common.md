---
version: v1
frozen_at: 2026-11-21
kind: common 片段
usage: 被 4 个任务模板前置引用，不是独立 prompt
source: src/run_idea.py build_tasks() 中的 common 变量（原文照抄）
---

产品创意：{{idea}}

联网市场调研资料：
{{research}}

请遵循以下原则：
1. 使用中文和 Markdown。
2. 区分已知事实、合理推断和待验证事项。
3. 市场信息尽量标注对应的来源网址。
4. 不得编造市场规模、销量、价格、调查数据或供应商报价。
5. 如果资料不足，请明确说明，不要把推测写成事实。
