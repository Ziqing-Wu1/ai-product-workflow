
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.run_idea import run_workflow

app = FastAPI(
    title="AI Product Incubation API",
    description="AI 产品孵化工作流后端接口",
    version="1.0.0",
)


class GenerateRequest(BaseModel):
    idea: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="需要孵化的产品创意",
    )


@app.get("/")
def root():
    return {
        "name": "AI Product Incubation API",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate")
def generate(request: GenerateRequest):
    idea = request.idea.strip()

    if not idea:
        raise HTTPException(
            status_code=422,
            detail="产品创意不能为空",
        )

    try:
        result = run_workflow(idea)
        return result

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    except Exception:
        # 不向 API 调用方暴露密钥、请求头或内部异常详情
        raise HTTPException(
            status_code=500,
            detail="工作流执行失败，请检查服务端终端日志",
        ) from None
