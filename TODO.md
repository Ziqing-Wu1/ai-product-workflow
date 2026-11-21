# TODO

> 规则：**一次只做一行**。做完把 `[ ]` 改 `[x]`，并写当天日期。
> 每行都必须能指向一个「可核验的产物」（文件、数字、URL），不是"学习 XX"这种动作。
> 建立于 2026-11-22。

---

## 已完成

- [x] 2026-11-21 `git push`：commit `2c99335`，远端 src/ai_client.py、api.py、market_research.py、PROMPT_LOG.md、eval/、prompts/ 全部 200 可访问
- [x] 2026-11-21 `.gitignore` 补 `*.bak` / `run_idea_full.txt` / `.pytest_cache/`
- [x] 2026-11-21 建 `prompts/v1/`（5 个模板原文冻结）+ `eval/cases.jsonl`（20 条）+ `eval/README.md` + `PROMPT_LOG.md`
- [x] 2026-11-22 全项目通读 + 跑通测试（23 passed，miniconda python 3.14.6）

---

## P0 · 本周（把已有资产变成证据，阻塞投递）

- [ ] **`README.md`**（现在远端 404，面试官点开是空白仓库）—— 结构见对话，8 个小节
- [ ] **`generate_text` 返回元信息**：`model` / `tokens_in` / `tokens_out` / `latency_ms` / `fallback_used`（现在只有 `print`，评测拿不到）
- [ ] **`run_idea.py` 改成读 `prompts/v1/`**：`run_workflow(idea, prompt_version="v1")`，版本号写进输出目录名
- [ ] **`eval/run_eval.py`**（约 60 行，自己写）：先 3 条 case × prd 一个任务跑通，再扩 20 条
- [ ] 跑 **v1 baseline**，数字填进 `PROMPT_LOG.md` 第一行
- [ ] `DECISIONS.md` 建文件，补前 3 条：为什么 idea 驱动不用 config / 为什么三模型 fallback / 为什么不用 LangChain
- [ ] 清 `skills/*.md` 的转义（`\#`→`#`、`\-`→`-`、`1\.`→`1.`），3 个文件、共 80 行转义

## P1 · 12 月（投递并行）

- [ ] **换模型**：`MODELS` 从 OpenRouter `:free` 改成配置驱动（`config/models.yaml`），主 DeepSeek-V4-Flash，备 GLM-4.7-Flash（免费），第三备硅基流动
- [ ] **`MODEL_COMPARISON.md`**：20 条 case × 3 模型 × prd，出对比表
- [ ] **RAG**：知识库改用「品类知识 / 渠道规范 / 合规红线 / 供应链常识」，**不要用 `skills/*.md`**（那是流程说明不是知识）
- [ ] RAG 切片 → bge-m3 embedding（硅基流动）→ SQLite 存向量 → numpy 余弦 top-3
- [ ] 量「检索命中率@3」，记进 `PROMPT_LOG.md`
- [ ] **异步化**：`requests` → `httpx.AsyncClient`，端点 `def` → `async def`
- [ ] **SQLite 记账表**：model / tokens / 延迟 / 折算成本；加一条查询「本月总成本 + P95 延迟」
- [ ] README 补「评测」小节，贴 baseline 和模型对比表

## P2 · 1 月（考完）

- [ ] Docker 化 + 部署拿公网 URL
- [ ] 限流 + 缓存（网关简化版，嫁接在 `api.py`，**不新开仓库**）
- [ ] `DECISIONS.md` 累计到 7 条，含 ≥2 条回滚记录
- [ ] Python 补：async / 类 / 装饰器 / 生成器，各写一个能跑的小例子
- [ ] 算法 hot100 easy
- [ ] 面试话术：3 个失败故事 + 4 个「为什么不做 X」

---

## 项目卫生（全项目通读后的结论，按严重程度）

### P0 · 会让面试官误判

- [ ] **删掉或归档老路径**：`src/main.py` + `workflow.py` + `validation.py` + `prd_generator.py` + `generate_prd.py` + `config/product.json`（约 600 行、10 月中旬的纯规则版，被 `run_idea.py` 取代）。`main.py` 这个名字最像入口，面试官第一眼会读它，然后以为「这项目就是拼 Markdown」
- [ ] **`generate_bundle.py`**：第 2 代实现，和第 3 代功能重叠，prompt 定义第三处重复 → 删或并入 `run_idea.py`
- [ ] **prompt 定义三处重复**：`run_idea.build_tasks` / `generate_bundle.TASKS` / `prompts/v1/*`。统一到 `prompts/`，代码只读文件

### P1 · 工程问题

- [ ] **import 风格统一**：`api.py` 用 `src.run_idea`，`run_idea.py` 手工 `sys.path.insert` 再用裸 `ai_client`。建议加 `src/__init__.py` + `pyproject.toml`，全部改成包内相对导入
- [ ] **`src/test_openrouter.py`、`src/test_tavily.py`** 是临时探针脚本，会被 pytest 收集，且暴露"当时在试 API"的痕迹 → 移到 `scripts/` 或删
- [ ] **测试改用 pytest 风格**：现在 `tests/` 混用 `unittest`，JD 明确写 pytest；且测的是老路径（`test_workflow`、`test_prd_generator`），新路径只有 `test_api` 覆盖
- [ ] `ai_client.py` 没有区分超时 / 429 / 5xx 的重试策略，只有 `timeout=120` 一把梭

### P2 · 小事

- [ ] `outputs/product_workflow_report.md` 是老路径产物，和 `outputs/idea_runs/` 混在一起
- [ ] 仓库加 `LICENSE`（开源项目基本礼仪）

---

## 非代码待办

- [ ] 简历重写（**阶段 2 才做**，12/01 起；等 RAG 和评测出数字，否则又是凭空写）
- [ ] 海投 50-100 个（12 月初），含大厂日常实习（字节财经明确招 2028/2029 届）
- [ ] 给周祺华发邮件（错开 2-3 天再发崔来中）
- [ ] 每天 20 分钟基础渗透：HTTP 状态码 / 索引 / Git / 并发，绑定项目里真实遇到的问题
