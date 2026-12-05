# TODO

> 规则：**一次只做一行**。做完把 `[ ]` 改 `[x]`，并写当天日期。
> 每行都必须能指向一个「可核验的产物」（文件、数字、URL），不是"学习 XX"这种动作。
> 建立于 2026-11-22，最后一次复查 2026-11-30 23:20（复查内容：`ai_client.py` 错误分流一条写精确 + 换模型时先修这条）。

---

## 已完成

- [x] 2026-11-21 `git push`：commit `2c99335`，远端 src/ai_client.py、api.py、market_research.py、PROMPT_LOG.md、eval/、prompts/ 全部 200 可访问
- [x] 2026-11-21 `.gitignore` 补 `*.bak` / `run_idea_full.txt` / `.pytest_cache/`
- [x] 2026-11-21 建 `prompts/v1/`（5 个模板原文冻结）+ `eval/cases.jsonl`（20 条）+ `eval/README.md` + `PROMPT_LOG.md`
- [x] 2026-11-22 全项目通读 + 跑通测试（23 passed，miniconda python 3.14.6）
- [x] 2026-11-22 老路径 13 个文件 `git mv` 到 `legacy/`（commit `4f06cea`），pytest 23 → 6 passed（少的 17 个全是废代码的测试）
- [x] 2026-11-22 探针脚本 `test_openrouter.py` / `test_tavily.py` 随老路径一并移入 `legacy/src/`
- [x] 2026-11-22 按「一个决策一次提交」拆成 3 个 commit 并推送（`4f06cea` 重构 / `c829180` 文档 / `278a61e` 评测标准）
- [x] 2026-11-22 `PROMPT_LOG.md` 补「每一行的完整写法」六行模板 + 两处「五项→六项」

---

## P0 · 本周（按这个顺序做，不要跳）

顺序的理由：**换模型必须在 baseline 之前**（模型是变量，换了标尺刻度，之前的数据全部作废）；README 第 6 节必须等 baseline 之后（否则数字是编的）。

- [ ] **① 清 `outputs/`**：`git rm -r --cached outputs` → `.gitignore` 加 `outputs/` → 建 `examples/campus-job-crawler/` 放最完整那份（6 个文件）→ 提交。15 分钟
- [ ] **② 换主力模型到阿里百炼直连**（`DASHSCOPE_API_KEY` + `dashscope compatible-mode` base_url）：只改 `ai_client.py` 三处（key 变量名 / API_URL / MODELS），先只接一家，**不要一次上三家**。动手前先在百炼控制台核对当前模型名
- [ ] **③ 换完重跑一次，覆盖 `examples/`**：原来那份是 OpenRouter 免费模型生成的，和 README 里写的模型对不上
- [ ] **④ `README.md` 先填不依赖数字的 5 节**：一句话定位 / 快速开始（写清用 `D:\miniconda3\python.exe`）/ 输入输出示例 / 目录说明 / 设计取舍 / 已知限制 / 待办 —— 共 8 节，只差「评测」那一节等 baseline
- [x] 2026-11-30 **⑤ `generate_text` 返回元信息**：拆成三层——`_call_models()` 返回 dict（text / model / tokens_in / tokens_out / latency_ms / fallback_used / attempts），`generate_text()` 包一层仍返回 str（老调用零改动），`generate_text_with_meta()` 给评测用。假响应验证过：正常路径 `fallback_used=False`，首个模型 503 时切到第二个且 `attempts` 记录两个模型；pytest 6 passed
- [x] 2026-11-26 **⑥ `run_idea.py` 改成读 `prompts/v1/`**：`load_prompt()` 自己写；4 个任务收成 `TASK_SPECS` 三元组；`run_workflow(idea, prompt_version="v1")`，版本号进输出目录名和 README；system prompt 移出循环改读 `system.md`。特征测试 before/after 去空白后 4/4 一致，pytest 6 passed，286 行 → 215 行
- [x] 2026-12-05 **⑦ `eval/run_eval.py`**：脚本已写（模型锁定、H1~H4 + sections.json、na/missing/invalid/pending 分开、F 只给候选）；用假响应冒烟验证 2 条 case × prd，正常 / fallback / 生成失败三分支均符合值域约定。真实 baseline 仍待 ⑧
- [ ] **⑧ 跑 v1 baseline**，数字填进 `PROMPT_LOG.md` 第一行 + README 第 6 节
- [ ] **⑨ `DECISIONS.md` 建文件**，补前 3 条：为什么 idea 驱动不用 config / 为什么换掉 OpenRouter 免费池 / 为什么 prompt 用目录快照

## P1 · 12 月（与投递并行）

- [ ] **`config/providers.json` 配置驱动**：把「一家硬编码」改成「多家可配」（base_url / key 环境变量名 / 模型名 / 优先级），代码不再认识具体厂商
- [ ] **跨供应商 fallback 真的能切**：人为把主模型名改错，验证自动切到第二家，且元信息记下 `fallback_used`
- [ ] **`MODEL_COMPARISON.md`**：20 条 case × 3 模型 × prd，出对比表。它和 `PROMPT_LOG.md` 是**两条轴**——一个测 prompt 版本，一个测模型
- [ ] **RAG**：知识库用「品类知识 / 渠道规范 / 合规红线 / 供应链常识」，**不要用 `skills/*.md`**（那是流程说明不是知识）
- [ ] RAG 切片 → `text-embedding-v4`（百炼，8K 上下文，100 万 token 免费）→ SQLite 存向量 → numpy 余弦 top-3
- [ ] 可选：接 `qwen3-rerank` 做精排，量「加 rerank 前后命中率差多少」（这才是能讲取舍的实验）
- [ ] 量「检索命中率@3」，记进 `PROMPT_LOG.md`
- [ ] **异步化**：`requests` → `httpx.AsyncClient`，端点 `def` → `async def`
- [ ] **SQLite 记账表**：model / tokens / 延迟 / 折算成本；加一条查询「本月总成本 + P95 延迟」
- [ ] README 补「评测」小节，贴 baseline 和模型对比表
- [ ] **修 `ai_client.py` 的错误分流**（原「超时策略」一条，2026-11-30 复查后写精确）：现在 `if not response.ok: continue` 不看状态码，400 参数错误、401 key 无效也会把三个模型全试一遍，最后只抛一句「所有模型都失败」，真实原因被三条无关报错埋掉。
  - 4xx（除 429）→ 直接 `raise`，不换模型
  - 429 / 5xx / 连接超时 → `continue` 换下一个
  - `timeout=120` 一把梭改成连接 / 读分开（如 `(10, 120)`），否则连不上也要干等 120 秒
  - 验证方式：把 `MODELS` 第一个改成不存在的模型名，看是否只报一次 404，而不是报三次
  - **做 ② 换模型时如果反复出现「所有模型都失败」，先修这条再排查**，否则百炼的真实报错（模型名写错、base_url 写错）会被三条噪音盖住

## P2 · 1 月（考完）

- [ ] **部署到托管平台拿公网 URL**（Render 或 HF Spaces）。**Docker 继续砍**——托管平台已经解决环境问题，写 Dockerfile 对一次性演示是浪费
- [ ] 限流 + 缓存（网关简化版，嫁接在 `api.py`，**不新开仓库**）
- [ ] `DECISIONS.md` 累计到 7 条，含 ≥2 条回滚记录
- [ ] Python 补：async / 类 / 装饰器 / 生成器，各写一个能跑的小例子
- [ ] 算法 hot100 easy
- [ ] 面试话术：3 个失败故事 + 4 个「为什么不做 X」

---

## 项目卫生

### P1 · 工程问题

- [ ] **import 风格统一**：`api.py` 用 `src.run_idea`，`run_idea.py` 手工 `sys.path.insert` 再用裸 `ai_client`。建议加 `src/__init__.py` + `pyproject.toml`，全部改成包内相对导入
- [ ] **测试改用 pytest 风格**：JD 明确写 pytest；且新路径只有 `test_api` 覆盖，生成逻辑 / fallback 逻辑 / 调研逻辑零覆盖
- [ ] 优先补一个纯函数的单元测试：`safe_name()`（产品名转合法文件夹名），5 行代码，能讲「Windows 非法字符边界」

### P2 · 小事

- [ ] `outputs/product_workflow_report.md` 是老路径产物，随 ① 一起处理
- [ ] 仓库加 `LICENSE`（开源项目基本礼仪）

### 已撤销（复查后判定不该做）

- ~~清 `skills/*.md` 的转义~~ → **撤销**。理由：`skills/` 已确认不能当 RAG 知识库（内容是「怎么写 PRD」的流程说明，和 `prompts/v1/` 功能重叠），修转义只是让它好看，没有收益。改为下面这一行
- [ ] **决定 `skills/` 去留**：三个 SKILL.md 现在既不是运行依赖、也不是知识库，悬在半空。二选一——移进 `legacy/`（承认它是历史包袱），或推倒重写成真正的领域知识（那是 RAG 阶段的事）→ 建议移 `legacy/`

---

## 非代码待办

- [ ] 简历重写（**阶段 2 才做**，12/01 起；等 RAG 和评测出数字，否则又是凭空写）。旧版全部作废，从 JD 能力项倒推
- [ ] 海投 50-100 个（12 月初），含大厂**日常实习**（字节财经明确招 2028/2029 届，不要自我筛掉）
- [ ] 给周祺华发邮件（错开 2-3 天再发崔来中）
- [ ] 每天 20 分钟基础渗透：HTTP 状态码 / 索引 / Git / 并发，绑定项目里真实遇到的问题
- [ ] 每天 1h Python（当前唯一阻塞项，代码不能全靠 AI 代写）

---

## 流程约束（不是任务，是规矩）

- 跑完 baseline 之前，**不许开 `prompts/v2/`**
- 每次改 prompt 前，先答三问：baseline 跑了吗 / 这次改动符合六行模板吗 / 还有哪些格子是空的
- `PROMPT_LOG.md` 不许事后回填；8 条记录不能全在同一天提交
