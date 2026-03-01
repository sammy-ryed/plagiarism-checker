"""
main.py – FastAPI backend for the Plagiarism Checker.

Endpoints:
  POST /api/check          – main plagiarism check
  POST /api/check/file     – upload PDF/DOCX/TXT
  GET  /api/health         – health check
  GET  /api/report/{id}    – download PDF report
"""

import io
import json
import os
import re
import time
import uuid
from typing import Any, Dict, Optional

import nltk
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from engine import analyse_text
from extractor import extract_text
from sources import gather_sources

# ---------------------------------------------------------------------------
# NLTK Setup
# ---------------------------------------------------------------------------
_NLTK_PACKAGES = {
    "punkt": "tokenizers/punkt",
    "punkt_tab": "tokenizers/punkt_tab",
    "stopwords": "corpora/stopwords",
    "wordnet": "corpora/wordnet",
    "omw-1.4": "corpora/omw-1.4",
    "averaged_perceptron_tagger": "taggers/averaged_perceptron_tagger",
    "averaged_perceptron_tagger_eng": "taggers/averaged_perceptron_tagger_eng",
    "maxent_ne_chunker": "chunkers/maxent_ne_chunker",
    "words": "corpora/words",
}
for _pkg, _path in _NLTK_PACKAGES.items():
    try:
        nltk.data.find(_path)
    except (LookupError, OSError):
        try:
            nltk.download(_pkg, quiet=True)
        except Exception:
            pass

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Plagiarism Checker API",
    description="Open-source academic plagiarism checker using TF-IDF, n-gram similarity, and free public APIs.",
    version="1.0.0",
)

# CORS – allow all origins (self-hosted tool)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory report cache (use Redis in production)
_report_cache: Dict[str, Any] = {}

# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class CheckRequest(BaseModel):
    text: str
    deep_check: bool = True
    title: Optional[str] = None


class CheckResponse(BaseModel):
    report_id: str
    overall_score: float
    sentence_count: int
    paragraph_count: int
    sentences: list
    paragraphs: list
    sources: list
    processing_time_ms: int
    mode: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.post("/api/check", response_model=CheckResponse)
async def check_text(req: CheckRequest):
    """Check a raw text string for plagiarism."""
    text = req.text.strip()
    if len(text) < 50:
        raise HTTPException(
            status_code=422,
            detail="Text must be at least 50 characters long.",
        )
    if len(text) > 100_000:
        raise HTTPException(
            status_code=422,
            detail="Text must be under 100,000 characters.",
        )
    return await _run_check(text, req.deep_check, req.title or "Pasted Text")


@app.post("/api/check/file", response_model=CheckResponse)
async def check_file(
    file: UploadFile = File(...),
    deep_check: bool = Form(True),
):
    """Upload a PDF, DOCX, or TXT file and check it for plagiarism."""
    allowed_types = {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
        "application/octet-stream",
    }
    filename = file.filename or ""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ("pdf", "docx", "doc", "txt", "md", ""):
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported file type: .{ext}. Supported: pdf, docx, txt",
        )

    content = await file.read()
    if len(content) > 20 * 1024 * 1024:  # 20 MB
        raise HTTPException(status_code=413, detail="File too large (max 20 MB).")

    try:
        text = extract_text(content, filename)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if len(text.strip()) < 50:
        raise HTTPException(
            status_code=422,
            detail="Could not extract enough text from the file.",
        )

    return await _run_check(text, deep_check, filename)


@app.get("/api/report/{report_id}")
async def download_report(report_id: str):
    """Download a PDF report for a previously checked document."""
    report_data = _report_cache.get(report_id)
    if not report_data:
        raise HTTPException(status_code=404, detail="Report not found or expired.")

    pdf_bytes = _generate_pdf_report(report_data)
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="plagiarism_report_{report_id[:8]}.pdf"'
        },
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


async def _run_check(text: str, deep_check: bool, title: str) -> CheckResponse:
    t0 = time.monotonic()

    # Gather sources (async API calls)
    sources = await gather_sources(text, deep_check=deep_check)

    # Run similarity engine (CPU-bound but fast enough for typical texts)
    result = analyse_text(text, sources)

    elapsed_ms = int((time.monotonic() - t0) * 1000)

    report_id = str(uuid.uuid4())
    report_data = {
        "report_id": report_id,
        "title": title,
        "text": text,
        "result": result,
        "mode": "deep" if deep_check else "quick",
    }
    # Cache for 30 minutes (simple TTL not implemented here – use TTLCache in production)
    _report_cache[report_id] = report_data
    # Keep cache from growing unbounded
    if len(_report_cache) > 500:
        oldest = list(_report_cache.keys())[0]
        del _report_cache[oldest]

    return CheckResponse(
        report_id=report_id,
        overall_score=result["overall_score"],
        sentence_count=result["sentence_count"],
        paragraph_count=result["paragraph_count"],
        sentences=result["sentences"],
        paragraphs=result["paragraphs"],
        sources=result["sources"],
        processing_time_ms=elapsed_ms,
        mode="deep" if deep_check else "quick",
    )


def _generate_pdf_report(report_data: Dict[str, Any]) -> bytes:
    """Generate a simple PDF report using fpdf2."""
    try:
        from fpdf import FPDF  # type: ignore

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # Title
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 10, "Plagiarism Check Report", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, f"Document: {report_data.get('title', 'Unknown')}", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 6, f"Mode: {report_data.get('mode', 'deep').capitalize()} Check", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

        result = report_data["result"]

        # Overall score
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, f"Overall Similarity Score: {result['overall_score']:.1f}%", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 6, f"Sentences analysed: {result['sentence_count']}", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 6, f"Paragraphs analysed: {result['paragraph_count']}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

        # Sources
        if result["sources"]:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, "Matched Sources", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9)
            for i, src in enumerate(result["sources"][:10], 1):
                title = src.get("title", "Unknown")[:90]
                score = src.get("max_similarity", 0)
                src_type = src.get("source_type", "")
                url = src.get("url", "")
                line = f"{i}. [{src_type.replace('_', ' ').title()}] {title} — {score:.1f}%"
                pdf.multi_cell(0, 5, line)
                if url:
                    pdf.set_text_color(0, 0, 200)
                    pdf.cell(0, 5, url[:100], new_x="LMARGIN", new_y="NEXT")
                    pdf.set_text_color(0, 0, 0)
            pdf.ln(4)

        # Sentence breakdown
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Sentence-Level Breakdown", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 8)
        for sent in result["sentences"][:50]:
            severity = sent.get("severity", "low")
            score = sent.get("score", 0)
            text = sent.get("text", "")[:200]
            prefix = f"[{score:.0f}%] "
            pdf.multi_cell(0, 4, prefix + text)
            pdf.ln(1)

        return bytes(pdf.output())
    except Exception as exc:
        # Fallback: plain-text PDF using reportlab
        try:
            from reportlab.lib.pagesizes import letter  # type: ignore
            from reportlab.pdfgen import canvas  # type: ignore

            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=letter)
            c.drawString(72, 750, "Plagiarism Report")
            c.drawString(72, 730, f"Score: {report_data['result']['overall_score']:.1f}%")
            c.save()
            return buf.getvalue()
        except Exception:
            return b"%PDF-1.4 (report generation failed)"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
