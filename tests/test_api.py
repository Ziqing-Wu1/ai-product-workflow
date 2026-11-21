
from fastapi.testclient import TestClient

from src.api import app

client = TestClient(app)


def test_root():
    """测试根路径是否正常"""
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_health():
    """测试健康检查接口"""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_generate_success(monkeypatch):
    """测试正常创意是否能够调用工作流"""

    def fake_run_workflow(idea):
        return {
            "idea": idea,
            "status": "success",
            "research_success": True,
            "success_count": 4,
            "total_count": 4,
            "output_dir": "outputs/test",
            "summary_file": "outputs/test/README.md",
            "files": [],
            "failed_tasks": [],
        }

    monkeypatch.setattr("src.api.run_workflow", fake_run_workflow)

    response = client.post(
        "/generate",
        json={"idea": "年轻人便携式茶叶试饮礼盒"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["success_count"] == 4


def test_generate_empty_idea():
    """测试空创意是否被拒绝"""

    response = client.post(
        "/generate",
        json={"idea": ""},
    )

    assert response.status_code == 422


def test_generate_whitespace_idea():
    """测试只有空格的创意是否被拒绝"""

    response = client.post(
        "/generate",
        json={"idea": "   "},
    )

    assert response.status_code == 422


def test_generate_missing_idea():
    """测试缺少 idea 参数时是否被拒绝"""

    response = client.post(
        "/generate",
        json={},
    )

    assert response.status_code == 422
