
import os
from pathlib import Path

from dotenv import load_dotenv
from tavily import TavilyClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

api_key = os.getenv("TAVILY_API_KEY")

if not api_key:
    raise RuntimeError(
        "未找到 TAVILY_API_KEY，请检查项目根目录的 .env 文件。"
    )

client = TavilyClient(api_key=api_key)

try:
    result = client.search(
        query="2026 中国年轻人 茶饮消费趋势",
        search_depth="basic",
        max_results=5,
    )

    print("联网搜索成功！")
    for index, item in enumerate(result.get("results", []), start=1):
        print(f"\n[{index}] {item.get('title', '无标题')}")
        print(f"网址：{item.get('url', '')}")
        print(f"摘要：{item.get('content', '')[:300]}")

except Exception as error:
    print(f"搜索失败：{error}")
