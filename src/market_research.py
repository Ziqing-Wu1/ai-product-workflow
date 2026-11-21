
import os
from pathlib import Path

from dotenv import load_dotenv
from tavily import TavilyClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def research_product(idea: str, output_dir: Path) -> str:
    """
    搜索产品相关的市场资料。
    返回调研文本，并将完整结果保存为 Markdown。
    """
    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise RuntimeError(
            "未找到 TAVILY_API_KEY，请检查项目根目录的 .env 文件。"
        )

    client = TavilyClient(api_key=api_key)

    queries = [
        f"{idea} 市场现状 消费趋势",
        f"{idea} 竞品 品牌 产品 定价",
        f"{idea} 消费者需求 用户评价",
    ]

    sections = [
        f"# {idea}：联网市场调研",
        "",
        "> 说明：以下内容来自联网搜索结果，摘要尚未逐篇核实。"
        "市场判断和价格信息需要进一步验证。",
        "",
    ]

    for query in queries:
        sections.extend([f"## 搜索主题：{query}", ""])

        try:
            result = client.search(
                query=query,
                search_depth="basic",
                max_results=3,
            )

            results = result.get("results", [])

            if not results:
                sections.extend(["本次没有获取到搜索结果。", ""])
                continue

            for index, item in enumerate(results, start=1):
                title = item.get("title", "无标题")
                url = item.get("url", "")
                content = item.get("content", "没有摘要")

                sections.extend([
                    f"### {index}. {title}",
                    "",
                    f"- 来源：{url}",
                    f"- 摘要：{content}",
                    "",
                ])

        except Exception as error:
            # 单个搜索主题失败，不影响其他主题
            sections.extend([
                f"本主题搜索失败：{error}",
                "",
            ])

    report = "\n".join(sections)
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "00_market_research.md"
    report_path.write_text(report, encoding="utf-8")

    print(f"联网调研已保存：{report_path}")

    return report
