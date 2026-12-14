
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("ARK_API_KEY")
API_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"

# 火山方舟。单模型：评测要「一次只有一个自变量」，跨供应商 fallback 属 TODO P1
MODELS = [
    "doubao-seed-2-1-lite-260915",
]

# 默认生成上限：8000 Token
# 3500 实测会把 prd/feasibility 截断在最后 1~2 节（finish_reason=length），
# 而截断会被 S 指标记成「模型漏写小节」，等于让 token 预算冒充模型能力。
# lite 实测接受 16000，取 8000 留余量
DEFAULT_MAX_TOKENS = 8000


def _call_models(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> dict:
    """按 MODELS 顺序尝试调用；当前 MODELS 只有一个模型，循环实际只跑一次。

    失败时不重试同一个模型（避免同一模型反复超时后还继续撞墙）。
    真正跨供应商的 fallback 属 TODO P1：届时 MODELS 里会有多个供应商的模型，
    本函数的循环和 fallback_used 记录都不用改。
    返回 dict：正文 + 本次调用的元信息（模型名 / token / 耗时 / 是否切换过模型）。
    """

    if not API_KEY:
        raise RuntimeError(
            "没有找到 ARK_API_KEY，请检查项目根目录的 .env 文件。"
        )

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    errors = []
    attempts = []

    for model in MODELS:
        attempts.append(model)

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.3,
            # doubao-seed 系列默认会开深度思考，思考过程先吃掉 max_tokens，
            # 正文本该写满 9 个小节却在半路被 finish_reason=length 截断 → S 虚假偏低
            "thinking": {"type": "disabled"},
        }

        print(f"\n正在尝试模型：{model}")
        started = time.perf_counter()

        try:
            response = requests.post(
                API_URL,
                headers=headers,
                json=payload,
                timeout=120,
            )

            if not response.ok:
                error = (
                    f"{model} 请求失败：HTTP {response.status_code}，"
                    f"{response.text[:200]}"
                )
                errors.append(error)
                print(error)
                continue

            data = response.json()
            choices = data.get("choices", [])
            usage = data.get("usage", {}) or {}

            if not choices:
                error = f"{model} 没有返回 choices。"
                errors.append(error)
                print(error)
                continue

            choice = choices[0]
            message = choice.get("message", {})
            content = message.get("content", "")

            # 兼容部分模型返回的分段文本格式
            if isinstance(content, list):
                content = "\n".join(
                    item.get("text", "")
                    for item in content
                    if isinstance(item, dict)
                    and isinstance(item.get("text"), str)
                )

            if isinstance(content, str) and content.strip():
                elapsed_ms = int((time.perf_counter() - started) * 1000)
                print(f"AI 使用模型：{data.get('model', model)}")
                print(f"生成结束原因：{choice.get('finish_reason')}")
                return {
                    "text": content.strip(),
                    "model": data.get("model", model),
                    "tokens_in": usage.get("prompt_tokens"),
                    "tokens_out": usage.get("completion_tokens"),
                    "latency_ms": elapsed_ms,
                    "fallback_used": len(attempts) > 1,
                    "attempts": attempts,
                }

            reason = choice.get("finish_reason")
            error = (
                f"{model} 返回空文本；结束原因={reason}；"
                f"生成 Token={usage.get('completion_tokens', '未知')}。"
            )
            errors.append(error)
            print(error)
            print("跳过当前模型，尝试下一个模型。")

        except (requests.RequestException, ValueError) as error:
            message = f"{model} 请求异常：{error}"
            errors.append(message)
            print(message)

    raise RuntimeError(
        "所有备用模型均未返回有效文本。\n"
        + "\n".join(errors[-5:])
    )


def generate_text(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> str:
    """只返回正文。原有调用方式保持不变。"""
    return _call_models(system_prompt, user_prompt, max_tokens)["text"]


def generate_text_with_meta(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> dict:
    """返回正文和元信息，供评测脚本记录 token、耗时和 fallback。"""
    return _call_models(system_prompt, user_prompt, max_tokens)
