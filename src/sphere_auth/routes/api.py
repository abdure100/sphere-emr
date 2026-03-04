"""Placeholder API routes for the SphereEMR UI."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api", tags=["api"])

tools_registry = [
    {"id": "filemaker_query", "name": "FileMaker Query", "description": "Query FileMaker database"},
    {"id": "laravel_agent", "name": "Laravel Agent", "description": "Execute Laravel operations"},
    {"id": "spherekb_search", "name": "SphereKB Search", "description": "Search knowledge base"},
]


@router.get("/tools", response_class=JSONResponse)
async def get_tools() -> dict:
    return {"tools": tools_registry}


@router.get("/runs", response_class=JSONResponse)
async def get_runs() -> dict:
    return {"runs": []}


@router.post("/runs")
async def create_run(request: Request) -> dict:
    return {"status": "success", "run_id": "run_new_123"}


@router.get("/models", response_class=JSONResponse)
async def get_models() -> dict:
    models = [
        {"id": "gpt-4", "name": "GPT-4", "provider": "openai", "status": "healthy"},
        {"id": "llama2-70b", "name": "Llama 2 70B", "provider": "local", "status": "healthy"},
        {"id": "mistral-7b", "name": "Mistral 7B", "provider": "local", "status": "unhealthy"},
    ]
    return {"models": models}


@router.get("/memory/search", response_class=JSONResponse)
async def search_memory(query: str = "") -> dict:
    return {"results": []}
