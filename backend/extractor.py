"""
extractor.py – Extract plain text from PDF, DOCX, or raw text input.
"""

import io
import re
from typing import Union


def extract_from_pdf_bytes(data: bytes) -> str:
    """Try pdfplumber first, fall back to PyPDF2."""
    text = ""

    # --- pdfplumber (better at text layout) ---
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = []
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                pages.append(page_text)
            text = "\n\n".join(pages)
        if text.strip():
            return _clean_extracted(text)
    except Exception:
        pass

    # --- PyPDF2 fallback ---
    try:
        import PyPDF2  # type: ignore

        reader = PyPDF2.PdfReader(io.BytesIO(data))
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
        text = "\n\n".join(pages)
        return _clean_extracted(text)
    except Exception as exc:
        raise ValueError(f"Could not extract text from PDF: {exc}") from exc


def extract_from_docx_bytes(data: bytes) -> str:
    """Extract text from a .docx file."""
    try:
        from docx import Document  # type: ignore

        doc = Document(io.BytesIO(data))
        paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
        return _clean_extracted("\n\n".join(paragraphs))
    except Exception as exc:
        raise ValueError(f"Could not extract text from DOCX: {exc}") from exc


def extract_text(
    content: Union[bytes, str],
    filename: str = "",
) -> str:
    """
    Universal extractor. Dispatches based on file extension or returns
    the string directly if content is already plain text.
    """
    if isinstance(content, str):
        return _clean_extracted(content)

    ext = filename.lower().split(".")[-1] if filename else ""
    if ext == "pdf":
        return extract_from_pdf_bytes(content)
    elif ext in ("docx", "doc"):
        return extract_from_docx_bytes(content)
    elif ext in ("txt", "md", ""):
        try:
            return _clean_extracted(content.decode("utf-8", errors="replace"))
        except Exception as exc:
            raise ValueError(f"Could not decode text file: {exc}") from exc
    else:
        # Try PDF first, then DOCX, then plain text
        for fn in (extract_from_pdf_bytes, extract_from_docx_bytes):
            try:
                result = fn(content)
                if result.strip():
                    return result
            except Exception:
                continue
        try:
            return _clean_extracted(content.decode("utf-8", errors="replace"))
        except Exception:
            raise ValueError("Unsupported file format or could not extract text.")


def _clean_extracted(text: str) -> str:
    """Normalise whitespace while preserving paragraph breaks."""
    # Remove null bytes and control characters (except newlines/tabs)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    # Collapse multiple spaces (but not newlines)
    text = re.sub(r"[^\S\n]+", " ", text)
    # Collapse 3+ newlines into 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
