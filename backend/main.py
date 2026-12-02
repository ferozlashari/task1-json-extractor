"""FastAPI server for the JSON extractor.  Run: uvicorn main:app --reload --port 8000"""
import os
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import extractor

app = FastAPI(title="JSON Extractor API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


class ExtractRequest(BaseModel):
    doc_type: Literal["invoice", "resume"]
    provider: Literal["gemini", "openai"] = "gemini"
    text: str = Field(min_length=10, description="Raw unstructured text")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def samples():
    return extractor.SAMPLES


@app.post("/api/extract")
def extract(req: ExtractRequest):
    try:
        model, attempts = extractor.extract(req.doc_type, req.text, req.provider)
    except extractor.MissingKeyError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except extractor.ExtractionError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:  # network / provider errors
        raise HTTPException(status_code=502, detail=f"LLM provider error: {e}")
    return {"data": model.model_dump(), "attempts": attempts}
