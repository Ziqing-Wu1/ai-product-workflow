
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

api_key = os.getenv("OPENROUTER_API_KEY")

if not api_key:
    raise SystemExit("没有找到 API Key，请检查项目根目录下的 .env 文件。")

url = "https://openrouter.ai/api/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
}

payload = {
    "model": "openrouter/free",
    "messages": [
        {
            "role": "system",
            "content": "你是一个简洁的中文助手，请直接回答用户问题。",
        },
        {
            "role": "user",
            "content": "请只回复：AI连接正常。",
        },
    ],
    "max_tokens": 500,
    "temperature": 0.2,
}

try:
    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=120,
    )

    print("HTTP 状态码：", response.status_code)

    if not response.ok:
        print("接口错误信息：", response.text[:1000])
        raise SystemExit(1)

    data = response.json()
    print("实际模型：", data.get("model"))
    print("请求 ID：", data.get("id"))
    print("Token 用量：", data.get("usage"))

    choices = data.get("choices", [])

    if not choices:
        print("诊断结果：接口没有返回 choices。")
        print("返回数据字段：", list(data.keys()))
        raise SystemExit(1)

    choice = choices[0]
    message = choice.get("message", {})
    content = message.get("content")

    print("结束原因 finish_reason：", choice.get("finish_reason"))
    print("回复内容类型：", type(content).__name__)
    print("回复内容：", repr(content))
    print("推理内容是否存在：", bool(message.get("reasoning")))

    if isinstance(content, str) and content.strip():
        print("\n诊断结果：AI 正常返回文本。")
    else:
        print("\n诊断结果：接口成功响应，但正文为空或格式不同。")

except requests.RequestException as error:
    print("网络请求失败：", error)
except ValueError as error:
    print("响应不是有效 JSON：", error)
