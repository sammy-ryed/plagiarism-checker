"""
sources.py – Query free public APIs for plagiarism checking.

Supported APIs (all free, no keys required):
  - Semantic Scholar  https://api.semanticscholar.org/graph/v1/
  - CrossRef          https://api.crossref.org/works
  - Wikipedia         https://en.wikipedia.org/api/rest_v1/

All functions are async and include rate limiting + error handling.
"""

import asyncio
import re
import urllib.parse
from typing import Any, Dict, List, Optional

import httpx

from engine import extract_key_sentences, extract_noun_phrases

# ---------------------------------------------------------------------------
# Shared HTTP client settings
# ---------------------------------------------------------------------------

TIMEOUT = httpx.Timeout(15.0, connect=5.0)
HEADERS = {
    "User-Agent": "PlagiarismChecker/1.0 (open-source academic tool; contact@example.com)"
}

MAX_RESULTS_PER_QUERY = 5   # increased from 3 for better coverage
RATE_LIMIT_DELAY = 0.4  # seconds between requests to same API


# ---------------------------------------------------------------------------
# Semantic Scholar
# ---------------------------------------------------------------------------

async def query_semantic_scholar(
    query: str,
    client: httpx.AsyncClient,
    limit: int = MAX_RESULTS_PER_QUERY,
) -> List[Dict[str, Any]]:
    """Search Semantic Scholar and return title + abstract."""
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query[:200],
        "limit": limit,
        "fields": "title,abstract,url,year,authors",
    }
    try:
        resp = await client.get(url, params=params, timeout=TIMEOUT, headers=HEADERS)
        if resp.status_code != 200:
            return []
        data = resp.json()
        results = []
        for paper in data.get("data", []):
            abstract = paper.get("abstract") or ""
            title = paper.get("title") or ""
            if not abstract and not title:
                continue
            results.append(
                {
                    "title": title,
                    "abstract": abstract,
                    "url": paper.get("url", ""),
                    "source_type": "semantic_scholar",
                    "year": paper.get("year"),
                }
            )
        return results
    except Exception:
        return []


# ---------------------------------------------------------------------------
# CrossRef
# ---------------------------------------------------------------------------

async def query_crossref(
    query: str,
    client: httpx.AsyncClient,
    limit: int = MAX_RESULTS_PER_QUERY,
) -> List[Dict[str, Any]]:
    """Search CrossRef works and return DOI + abstract snippet."""
    url = "https://api.crossref.org/works"
    params = {
        "query": query[:200],
        "rows": limit,
        "select": "DOI,title,abstract,URL",
    }
    try:
        resp = await client.get(url, params=params, timeout=TIMEOUT, headers=HEADERS)
        if resp.status_code != 200:
            return []
        items = resp.json().get("message", {}).get("items", [])
        results = []
        for item in items:
            title = ""
            if isinstance(item.get("title"), list) and item["title"]:
                title = item["title"][0]
            abstract = _strip_jats(item.get("abstract", ""))
            doi = item.get("DOI", "")
            link = item.get("URL", f"https://doi.org/{doi}" if doi else "")
            if not title and not abstract:
                continue
            results.append(
                {
                    "title": title,
                    "abstract": abstract,
                    "url": link,
                    "doi": doi,
                    "source_type": "crossref",
                }
            )
        return results
    except Exception:
        return []


def _strip_jats(text: str) -> str:
    """Remove JATS XML tags from CrossRef abstracts."""
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


# ---------------------------------------------------------------------------
# Wikipedia
# ---------------------------------------------------------------------------

async def query_wikipedia(
    phrase: str,
    client: httpx.AsyncClient,
) -> Optional[Dict[str, Any]]:
    """Fetch Wikipedia page summary for a noun phrase."""
    encoded = urllib.parse.quote(phrase)
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}"
    try:
        resp = await client.get(url, timeout=TIMEOUT, headers=HEADERS)
        if resp.status_code != 200:
            return None
        data = resp.json()
        if data.get("type") == "disambiguation":
            return None
        extract = data.get("extract", "")
        title = data.get("title", "")
        page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
        if not extract:
            return None
        return {
            "title": title,
            "abstract": extract,
            "url": page_url,
            "source_type": "wikipedia",
        }
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Orchestrator: gather all sources for a text
# ---------------------------------------------------------------------------

async def gather_sources(
    text: str,
    deep_check: bool = True,
) -> List[Dict[str, Any]]:
    """
    Extract key sentences & noun phrases from text, then query all APIs.
    Returns deduplicated list of source documents.
    """
    if not deep_check:
        return []

    key_sentences = extract_key_sentences(text, top_n=3)
    noun_phrases = extract_noun_phrases(text, top_n=5)

    all_sources: List[Dict[str, Any]] = []

    async with httpx.AsyncClient() as client:
        tasks = []

        # Semantic Scholar: query top sentences
        for sentence in key_sentences[:5]:
            tasks.append(query_semantic_scholar(sentence, client))
            await asyncio.sleep(RATE_LIMIT_DELAY)

        # CrossRef: query top sentences
        for sentence in key_sentences[:3]:
            tasks.append(query_crossref(sentence, client))
            await asyncio.sleep(RATE_LIMIT_DELAY)

        # Wikipedia: query noun phrases + top sentence
        for phrase in noun_phrases[:6]:
            tasks.append(_wikipedia_task(phrase, client))
        # Also query Wikipedia with key sentence words (catches encyclopaedia articles)
        for sentence in key_sentences[:2]:
            short_query = " ".join(sentence.split()[:8])  # first 8 words
            tasks.append(_wikipedia_task(short_query, client))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                continue
            if isinstance(result, list):
                all_sources.extend(result)
            elif isinstance(result, dict):
                all_sources.append(result)

    # Deduplicate by URL / title
    seen_urls: set = set()
    seen_titles: set = set()
    unique: List[Dict[str, Any]] = []
    for src in all_sources:
        url_key = src.get("url", "").strip().lower()
        title_key = src.get("title", "").strip().lower()[:80]
        if url_key and url_key in seen_urls:
            continue
        if title_key and title_key in seen_titles:
            continue
        if url_key:
            seen_urls.add(url_key)
        if title_key:
            seen_titles.add(title_key)
        unique.append(src)

    return unique


async def _wikipedia_task(
    phrase: str,
    client: httpx.AsyncClient,
) -> Optional[Dict[str, Any]]:
    await asyncio.sleep(RATE_LIMIT_DELAY)
    return await query_wikipedia(phrase, client)
