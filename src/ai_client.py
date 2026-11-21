
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("OPENROUTER_API_KEY")
API_URL = "https://openrouter.ai/api/v1/chat/completions"

# 优先使用已经成功返回正文的模型
MODELS = [
    "nvidia/nemotron-3.5-lightning:free",
    "recursive/flint-v1.0:free",
    "openrouter/free",
]

# 默认生成上限：3500 Token
DEFAULT_MAX_TOKENS = 3500


def generate_text(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> str:
    """调用免费模型；失败时切换模型，避免反复重试同一模型。"""

    if not API_KEY:
        raise RuntimeError(
            "没有找到 OPENROUTER_API_KEY，请检查项目根目录的 .env 文件。"
        )

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    errors = []

    for model in MODELS:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.3,
        }

        print(f"\n正在尝试模型：{model}")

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
                print(f"AI 使用模型：{data.get('model', model)}")
                print(f"生成结束原因：{choice.get('finish_reason')}")
                return content.strip()

            reason = choice.get("finish_reason")
            usage = data.get("usage", {})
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
