# legacy/ — 历史实现存档

这里的代码**不再被任何现行代码引用**，也不会被 CI / pytest 收集（测试在本目录内，不在 `tests/` 下）。

## 里面是什么

第一代实现（2026 年 10 月中旬）：**纯规则脚本，不调用任何大模型**。

- 读 `config/product.json`（写死一款大红袍茶礼盒的配置）
- 用 `if category == "tea"` 这类分支拼出任务清单和 PRD 模板
- 输出 Markdown 文本拼接结果

它在功能上已被 `src/run_idea.py` + `src/ai_client.py` + `src/market_research.py` 完全取代。

## 为什么保留而不直接删除

1. **留作演进对照**：面试或复盘时可以直观对比「规则模板 → LLM 生成」的差别，不用翻 30 天前的 git 历史。
2. **回滚成本为零**：`git mv` 反向操作即可。

## 什么时候该真删

等你确认不再需要对照、且 `src/` 的新实现已经能覆盖全部功能（PRD / 可行性 / 包装 / 文案四份文档）之后，直接 `git rm -r legacy/` 即可。

## 已知问题（不修，仅记录）

- 只支持 `tea` 和 `car_accessory` 两个品类，其他品类直接抛异常
- `skills/*.md` 的加载器 `skill_loader.py` 在这里，它解析的是带 `\#` 转义的伪 Markdown（那批文件本身格式有问题）
- 测试用的是标准库 `unittest`，不是 pytest 风格
