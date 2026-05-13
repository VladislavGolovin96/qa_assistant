"""
main.py — точка входа QA Assistant

REST API через FastAPI + CLI режим.
"""

import time
import uuid
from contextlib import asynccontextmanager
from fastapi import File, UploadFile
from fastapi.staticfiles import StaticFiles


from dotenv import load_dotenv
load_dotenv()

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from agents.graph import qa_graph
from observability.logger import setup_logging
from observability.metrics import (
    pipeline_duration,
    pipeline_requests,
    start_metrics_server,
    critic_score_gauge,
    iteration_count,
)
from tools.db import init_db


# ── Lifecycle 

@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    init_db()
    start_metrics_server(port=8002)
    yield


app = FastAPI(
    title="QA Assistant",
    description="Мультиагентная система генерации тест-кейсов",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/ui", StaticFiles(directory="static", html=True), name="static")



#  Схемы 

class GenerateRequest(BaseModel):
    input: str
    output_format: str = "markdown"


class GenerateResponse(BaseModel):
    session_id: str
    report: str
    critic_score: float
    iterations: int
    source_type: str


#  Роуты 

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest):
    if not req.input.strip():
        raise HTTPException(status_code=400, detail="Input cannot be empty")

    session_id = str(uuid.uuid4())
    start = time.time()

    initial_state = {
        "input": req.input,
        "session_id": session_id,
        "source_type": "unknown",
        "analyzed_context": {},
        "test_cases": [],
        "critic_score": 0.0,
        "critic_feedback": "",
        "iteration": 0,
        "final_report": "",
        "error": "",
        "messages": [],
    }

    try:
        result = qa_graph.invoke(initial_state)
    except Exception as e:
        pipeline_requests.labels(source_type="unknown", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))

    elapsed = time.time() - start
    source_type = result.get("source_type", "unknown")

    pipeline_requests.labels(source_type=source_type, status="success").inc()
    pipeline_duration.observe(elapsed)

    critic_score_gauge.set(result.get("critic_score", 0.0))
    iteration_count.observe(result.get("iteration", 1))

    if result.get("error"):
        raise HTTPException(status_code=422, detail=result["error"])

    return GenerateResponse(
        session_id=session_id,
        report=result.get("final_report", ""),
        critic_score=result.get("critic_score", 0.0),
        iterations=result.get("iteration", 1),
        source_type=source_type,
    )


@app.post("/generate/file")
async def generate_from_file(file: UploadFile = File(...)):
    content = await file.read()
    try:
        input_text = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded")

    if not input_text.strip():
        raise HTTPException(status_code=400, detail="File is empty")

    session_id = str(uuid.uuid4())
    start = time.time()

    initial_state = {
        "input": input_text,
        "session_id": session_id,
        "source_type": "unknown",
        "analyzed_context": {},
        "test_cases": [],
        "critic_score": 0.0,
        "critic_feedback": "",
        "iteration": 0,
        "final_report": "",
        "error": "",
        "messages": [],
    }

    try:
        result = qa_graph.invoke(initial_state)
    except Exception as e:
        pipeline_requests.labels(source_type="unknown", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))

    elapsed = time.time() - start
    source_type = result.get("source_type", "unknown")

    pipeline_requests.labels(source_type=source_type, status="success").inc()
    pipeline_duration.observe(elapsed)

    if result.get("error"):
        raise HTTPException(status_code=422, detail=result["error"])

    return GenerateResponse(
        session_id=session_id,
        report=result.get("final_report", ""),
        critic_score=result.get("critic_score", 0.0),
        iterations=result.get("iteration", 1),
        source_type=source_type,
    )



if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)