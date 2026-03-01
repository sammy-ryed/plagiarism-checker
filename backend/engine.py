"""
engine.py – Similarity algorithms (works fully offline, semantic model is optional)

Accuracy improvements over v2:
  v3.1  BERT semantic similarity  – sentence-transformers all-MiniLM-L6-v2 (~90 MB,
         downloaded once).  Catches parophrase / synonym substitution that lexical
         methods miss entirely.  Contributes 35 % of the combined score.
  v3.2  Sliding-window passage comparison – input sentences are also compared in
         overlapping 2- and 3-sentence windows.  Paragraph-level copying that
         hides across multiple individually-innocent sentences is now detected.
  v3.3  5-word shingle similarity (Winnowing / Turnitin-style) – a 5-word exact
         shingle match is near-impossible by chance; blended into char-ngram score.
  v3.4  Richer source chunks – source abstracts now produce individual sentences
         AND consecutive sentence pairs, so passage-level source matches are found.
  v3.5  Max-sentence safety-floor – a document with even one ≥90 % sentence is
         guaranteed at least 60 % overall score, preventing dilution by original text.

Previous improvements (v2):
  1. Lemmatisation (WordNetLemmatizer + POS tagging)
  2. Containment score  |A∩B|/|A|
  3. Char 4-gram similarity
  4. Sentence-to-sentence comparison (not sentence-vs-whole-abstract)
  5. 75th-percentile + mean overall score
"""

import re
import string
from typing import List, Dict, Any

# torch MUST be imported before numpy on Windows to avoid c10.dll DLL conflict.
# If sentence-transformers is not installed this is a no-op.
try:
    import torch  # noqa: F401
except Exception:
    pass

import numpy as np
import nltk
from nltk.tokenize import sent_tokenize, word_tokenize
from nltk.corpus import stopwords, wordnet
from nltk.stem import WordNetLemmatizer
from nltk.util import ngrams
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ---------------------------------------------------------------------------
# NLTK data – download silently if not present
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

_STOP_WORDS: set = set()
try:
    _STOP_WORDS = set(stopwords.words("english"))
except Exception:
    pass

_lemmatizer = WordNetLemmatizer()

# Lazy-loaded BERT-based semantic model (all-MiniLM-L6-v2, ~90 MB download once)
_semantic_model = None
_semantic_model_tried = False


# ---------------------------------------------------------------------------
# Text pre-processing
# ---------------------------------------------------------------------------

def _wordnet_pos(treebank_tag: str) -> str:
    """Map Penn Treebank POS tag → WordNet POS constant."""
    if treebank_tag.startswith("J"):
        return wordnet.ADJ
    elif treebank_tag.startswith("V"):
        return wordnet.VERB
    elif treebank_tag.startswith("R"):
        return wordnet.ADV
    return wordnet.NOUN


def clean_text(text: str) -> str:
    """Lowercase, remove punctuation, collapse whitespace."""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def lemmatize_tokens(tokens: List[str]) -> List[str]:
    """POS-aware lemmatisation: running→run, ran→run, better→good."""
    try:
        tagged = nltk.pos_tag(tokens)
        return [
            _lemmatizer.lemmatize(word, _wordnet_pos(pos))
            for word, pos in tagged
        ]
    except Exception:
        return [_lemmatizer.lemmatize(t) for t in tokens]


def tokenize_and_lemmatize(text: str) -> List[str]:
    """Clean → tokenise → remove stopwords → lemmatise."""
    tokens = word_tokenize(clean_text(text))
    tokens = [t for t in tokens if t not in _STOP_WORDS and len(t) > 1]
    return lemmatize_tokens(tokens)


def tokenize_sentences(text: str) -> List[str]:
    """Return a list of non-empty sentences."""
    try:
        sentences = sent_tokenize(text)
    except Exception:
        sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in sentences if len(s.strip()) > 15]


def tokenize_paragraphs(text: str) -> List[str]:
    """Split text on blank lines; fall back to sentence chunks."""
    raw = re.split(r"\n\s*\n", text.strip())
    paragraphs = [p.strip() for p in raw if len(p.strip()) > 30]
    if not paragraphs:
        sentences = tokenize_sentences(text)
        chunk_size = 5
        paragraphs = [
            " ".join(sentences[i: i + chunk_size])
            for i in range(0, len(sentences), chunk_size)
        ]
    return [p for p in paragraphs if p]


# ---------------------------------------------------------------------------
# Core similarity measures
# ---------------------------------------------------------------------------

def _token_set(text: str) -> set:
    """Lemmatised, stop-word-free token set for a piece of text."""
    return set(tokenize_and_lemmatize(text))


def _ngram_set(text: str, n: int) -> set:
    tokens = tokenize_and_lemmatize(text)
    return set(ngrams(tokens, n)) if len(tokens) >= n else set()


def jaccard_similarity(set_a: set, set_b: set) -> float:
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def containment_score(text_a: str, text_b: str) -> float:
    """
    Containment: |A ∩ B| / |A|
    Answers "what fraction of A's bigrams appear in B?"
    High when a SHORT sentence is copy-pasted into a LONG source – 
    where Jaccard would be diluted by source length.
    """
    bi_a = _ngram_set(text_a, 2)
    bi_b = _ngram_set(text_b, 2)
    if not bi_a:
        return 0.0
    return len(bi_a & bi_b) / len(bi_a)


def word_ngram_similarity(text_a: str, text_b: str) -> float:
    """Combined bigram + trigram Jaccard (lemmatised tokens)."""
    bi_score = jaccard_similarity(_ngram_set(text_a, 2), _ngram_set(text_b, 2))
    tri_score = jaccard_similarity(_ngram_set(text_a, 3), _ngram_set(text_b, 3))
    return 0.5 * bi_score + 0.5 * tri_score


def char_ngram_similarity(text_a: str, text_b: str, n: int = 4) -> float:
    """Character-level n-gram Jaccard. Catches near-copies / minor word changes."""
    a = clean_text(text_a)
    b = clean_text(text_b)
    if len(a) < n or len(b) < n:
        return 0.0
    set_a = set(a[i: i + n] for i in range(len(a) - n + 1))
    set_b = set(b[i: i + n] for i in range(len(b) - n + 1))
    return jaccard_similarity(set_a, set_b)


# ---------------------------------------------------------------------------
# TF-IDF cosine similarity (sublinear TF for better short-text handling)
# ---------------------------------------------------------------------------

def batch_tfidf_cosine(query: str, corpus: List[str]) -> List[float]:
    """Cosine similarity of query against each item in corpus."""
    if not corpus:
        return []
    try:
        docs = [query] + corpus
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,      # log(1+tf) — less sensitive to repeated terms
            min_df=1,
        )
        tfidf = vectorizer.fit_transform(docs)
        scores = cosine_similarity(tfidf[0:1], tfidf[1:]).flatten()
        return [float(s) for s in scores]
    except Exception:
        return [0.0] * len(corpus)


# ---------------------------------------------------------------------------
# Combined weighted score
# New weights tuned for academic plagiarism detection:
#   cosine      35%  – global topic similarity
#   containment 30%  – catches short copied phrases in long sources
#   word_ngram  20%  – word-level overlap (lemma-normalised)
#   char_ngram  15%  – catches near-copies and minor paraphrasing
# ---------------------------------------------------------------------------

def combined_score(
    cosine: float,
    containment: float,
    word_jac: float,
    char_jac: float,
    semantic: float = 0.0,
) -> float:
    """
    5-component weighted score.

    With semantic model available (preferred):
      semantic     35 %  – BERT cosine; catches paraphrases lexical methods miss
      containment  25 %  – bigram containment; short phrase copied into long source
      cosine       20 %  – TF-IDF; global topic overlap
      word_ngram   12 %  – lemmatised 2+3-gram Jaccard
      char_ngram    8 %  – 4-char Jaccard; near-copy / one-word substitutions

    Without semantic model (graceful fallback to v2 lexical weights):
      cosine 35 % + containment 30 % + word_ngram 20 % + char_ngram 15 %
    """
    if semantic > 0.0:
        return (
            0.35 * semantic
            + 0.25 * containment
            + 0.20 * cosine
            + 0.12 * word_jac
            + 0.08 * char_jac
        )
    return 0.35 * cosine + 0.30 * containment + 0.20 * word_jac + 0.15 * char_jac


# ---------------------------------------------------------------------------
# Semantic similarity via sentence-transformers (BERT)
# ---------------------------------------------------------------------------

def _get_semantic_model():
    """Lazy-load all-MiniLM-L6-v2 (~90 MB, downloaded once to cache)."""
    global _semantic_model, _semantic_model_tried
    if _semantic_model_tried:
        return _semantic_model
    _semantic_model_tried = True
    try:
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415
        _semantic_model = SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        _semantic_model = None
    return _semantic_model


def batch_semantic_cosine(query: str, corpus: List[str]) -> List[float]:
    """
    Encode query + all corpus items in ONE forward pass and return cosine scores.
    Much faster than encoding each pair separately.
    Returns all-zeros if sentence-transformers is not installed.
    """
    if not corpus:
        return []
    model = _get_semantic_model()
    if model is None:
        return [0.0] * len(corpus)
    try:
        all_texts = [query] + corpus
        embs = model.encode(all_texts, convert_to_numpy=True, show_progress_bar=False)
        scores = cosine_similarity(embs[0:1], embs[1:]).flatten()
        return [max(0.0, float(s)) for s in scores]
    except Exception:
        return [0.0] * len(corpus)


# ---------------------------------------------------------------------------
# K-word shingle similarity  (Winnowing / Turnitin-style)
# A 5-word exact shingle match is almost impossible by chance —
# extremely strong evidence of verbatim copying.
# ---------------------------------------------------------------------------

def shingle_similarity(text_a: str, text_b: str, k: int = 5) -> float:
    """
    K-word shingle Jaccard similarity (default k=5).
    Falls back to word_ngram_similarity when texts are too short.
    """
    toks_a = tokenize_and_lemmatize(text_a)
    toks_b = tokenize_and_lemmatize(text_b)
    if len(toks_a) < k or len(toks_b) < k:
        return word_ngram_similarity(text_a, text_b)
    s_a = set(ngrams(toks_a, k))
    s_b = set(ngrams(toks_b, k))
    return jaccard_similarity(s_a, s_b)


# ---------------------------------------------------------------------------
# Sliding-window passage builder
# Comparing consecutive sentences together catches paragraph-level copying
# that per-sentence comparison misses when each sentence alone scores low.
# ---------------------------------------------------------------------------

def build_sliding_windows(
    sentences: List[str],
    sizes: List[int] = [2, 3],
) -> List[tuple]:
    """
    Returns list of (window_text, [sent_indices]) for every overlapping window
    of the given sizes across the sentence list.
    """
    windows: List[tuple] = []
    for size in sizes:
        for i in range(len(sentences) - size + 1):
            wtext = " ".join(sentences[i : i + size])
            windows.append((wtext, list(range(i, i + size))))
    return windows


# ---------------------------------------------------------------------------
# Source text decomposition
# Compare input sentence against EACH source sentence individually,
# not against the whole abstract blob (much more precise).
# ---------------------------------------------------------------------------

def _build_source_chunks(doc: Dict[str, Any]) -> List[str]:
    """
    Break a source document into chunks for fine-grained comparison.
    Returns:
      • Individual sentences from the abstract
      • Overlapping 2-sentence windows from the abstract
        (catches passage-level matches invisible at single-sentence level)
      • The document title
    """
    chunks: List[str] = []
    abstract = doc.get("abstract", "")
    title = doc.get("title", "")
    if abstract:
        sents = tokenize_sentences(abstract)
        if sents:
            chunks.extend(sents)
            # Add consecutive sentence pairs as extra chunks
            for i in range(len(sents) - 1):
                chunks.append(sents[i] + " " + sents[i + 1])
        else:
            chunks.append(abstract)
    if title:
        chunks.append(title)
    return [c for c in chunks if c.strip()]


# ---------------------------------------------------------------------------
# Key sentence / noun phrase extraction for API queries
# ---------------------------------------------------------------------------

def extract_key_sentences(text: str, top_n: int = 5) -> List[str]:
    """Return the top-n information-dense sentences (by unique content word count)."""
    sentences = tokenize_sentences(text)
    if not sentences:
        return []

    def _density(s: str) -> float:
        tokens = tokenize_and_lemmatize(s)
        return len(set(t for t in tokens if len(t) > 3))

    return sorted(sentences, key=_density, reverse=True)[:top_n]


def extract_noun_phrases(text: str, top_n: int = 6) -> List[str]:
    """Extract noun phrases using NLTK POS tagging."""
    try:
        tokens = word_tokenize(text)
        tagged = nltk.pos_tag(tokens)
        grammar = r"NP: {<DT>?<JJ>*<NN.*>+}"
        cp = nltk.RegexpParser(grammar)
        tree = cp.parse(tagged)
        phrases = []
        for subtree in tree.subtrees(filter=lambda t: t.label() == "NP"):
            phrase = " ".join(word for word, tag in subtree.leaves())
            if len(phrase.split()) >= 2:
                phrases.append(phrase)
        seen: set = set()
        result = []
        for p in phrases:
            lp = p.lower()
            if lp not in seen:
                seen.add(lp)
                result.append(p)
        return result[:top_n]
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Main analysis function
# ---------------------------------------------------------------------------

SentenceResult = Dict[str, Any]
ParagraphResult = Dict[str, Any]
AnalysisResult = Dict[str, Any]


def analyse_text(
    input_text: str,
    source_documents: List[Dict[str, Any]],
) -> AnalysisResult:
    """
    Core analysis: compare input_text against a list of source documents.

    Each source document is a dict with keys:
        title, abstract, url (optional), source_type

    Each source document is split into sentence-level chunks so that
    comparisons are sentence-to-sentence (not sentence-to-whole-abstract),
    giving much higher precision.
    """
    sentences = tokenize_sentences(input_text)
    paragraphs = tokenize_paragraphs(input_text)

    if not sentences:
        return {
            "overall_score": 0.0,
            "sentences": [],
            "paragraphs": [],
            "sources": [],
            "sentence_count": 0,
            "paragraph_count": 0,
        }

    # Build per-document sentence chunks for fine-grained comparison
    # Each entry: (doc_index, chunk_text)
    all_chunks: List[tuple] = []  # (doc_idx, chunk_text)
    for doc_idx, doc in enumerate(source_documents):
        for chunk in _build_source_chunks(doc):
            all_chunks.append((doc_idx, chunk))

    chunk_texts = [c[1] for c in all_chunks]

    # ---------- sentence-level analysis ----------
    sentence_results: List[SentenceResult] = []
    all_sentence_scores: List[float] = []
    # Store mutable best-score dicts so sliding-window phase can boost them
    sentence_store: List[Dict[str, Any]] = []

    for sent in sentences:
        best_cosine = 0.0
        best_containment = 0.0
        best_wjac = 0.0
        best_cjac = 0.0
        best_semantic = 0.0
        best_source_idx = -1
        best_combined = 0.0

        if chunk_texts:
            cosine_scores = batch_tfidf_cosine(sent, chunk_texts)
            sem_scores = batch_semantic_cosine(sent, chunk_texts)  # BERT
            for chunk_pos, (doc_idx, chunk_text) in enumerate(all_chunks):
                cos = cosine_scores[chunk_pos]
                sem = sem_scores[chunk_pos] if sem_scores else 0.0
                cont = containment_score(sent, chunk_text)
                wjac = word_ngram_similarity(sent, chunk_text)
                cjac = char_ngram_similarity(sent, chunk_text)
                # Shingle bonus: add 5-word shingle score if texts are long enough
                shing = shingle_similarity(sent, chunk_text, k=5)
                # Merge shingle into char_ngram — takes the higher of the two
                cjac = max(cjac, shing * 0.8)
                comb = combined_score(cos, cont, wjac, cjac, sem)
                if comb > best_combined:
                    best_combined = comb
                    best_cosine = cos
                    best_containment = cont
                    best_wjac = wjac
                    best_cjac = cjac
                    best_semantic = sem
                    best_source_idx = doc_idx

        entry = {
            "combined": best_combined,
            "cosine": best_cosine,
            "containment": best_containment,
            "jaccard": best_wjac,
            "char_ngram": best_cjac,
            "semantic": best_semantic,
            "source_idx": best_source_idx,
        }
        sentence_store.append(entry)

    # ---------- sliding-window boost ----------
    # Compare overlapping 2- and 3-sentence passages against source chunks.
    # A passage may score high even when individual sentences score low
    # (common in paraphrase/lightly-edited copying that distributes the
    # overlap across multiple sentences).
    if len(sentences) >= 2 and chunk_texts:
        for window_text, sent_indices in build_sliding_windows(sentences, sizes=[2, 3]):
            win_cos = batch_tfidf_cosine(window_text, chunk_texts)
            win_sem = batch_semantic_cosine(window_text, chunk_texts)
            for pos, (doc_idx, chunk_text) in enumerate(all_chunks):
                cos = win_cos[pos]
                sem = win_sem[pos] if win_sem else 0.0
                cont = containment_score(window_text, chunk_text)
                wjac = word_ngram_similarity(window_text, chunk_text)
                cjac = char_ngram_similarity(window_text, chunk_text)
                comb = combined_score(cos, cont, wjac, cjac, sem)
                # Only propagate to constituent sentences if the window is a
                # significantly stronger match than what the sentence found alone.
                # Apply a 0.90 discount so a window match never inflates more
                # than being 90 % as believable as a direct sentence match.
                boosted = comb * 0.90
                for sent_idx in sent_indices:
                    if boosted > sentence_store[sent_idx]["combined"]:
                        sentence_store[sent_idx]["combined"] = boosted
                        sentence_store[sent_idx]["source_idx"] = doc_idx
                        if sem > sentence_store[sent_idx]["semantic"]:
                            sentence_store[sent_idx]["semantic"] = sem
                        if cos > sentence_store[sent_idx]["cosine"]:
                            sentence_store[sent_idx]["cosine"] = cos
                        if cont > sentence_store[sent_idx]["containment"]:
                            sentence_store[sent_idx]["containment"] = cont

    # Build final sentence_results from sentence_store
    for sent, entry in zip(sentences, sentence_store):
        all_sentence_scores.append(entry["combined"])
        sentence_results.append(
            {
                "text": sent,
                "score": round(entry["combined"] * 100, 1),
                "cosine": round(entry["cosine"] * 100, 1),
                "containment": round(entry["containment"] * 100, 1),
                "jaccard": round(entry["jaccard"] * 100, 1),
                "char_ngram": round(entry["char_ngram"] * 100, 1),
                "semantic": round(entry["semantic"] * 100, 1),
                "source_index": entry["source_idx"],
                "severity": _severity(entry["combined"]),
            }
        )

    # ---------- paragraph-level analysis ----------
    paragraph_results: List[ParagraphResult] = []
    for para in paragraphs:
        best_combined = 0.0
        best_src_idx = -1

        if chunk_texts:
            cosine_scores = batch_tfidf_cosine(para, chunk_texts)
            sem_scores = batch_semantic_cosine(para, chunk_texts)
            for pos, (doc_idx, chunk_text) in enumerate(zip(cosine_scores, [c[1] for c in all_chunks])):
                cos = cosine_scores[pos]
                sem = sem_scores[pos] if sem_scores else 0.0
                cont = containment_score(para, chunk_text)
                wjac = word_ngram_similarity(para, chunk_text)
                cjac = char_ngram_similarity(para, chunk_text)
                comb = combined_score(cos, cont, wjac, cjac, sem)
                if comb > best_combined:
                    best_combined = comb
                    best_src_idx = doc_idx

        paragraph_results.append(
            {
                "text": para[:300] + ("…" if len(para) > 300 else ""),
                "score": round(best_combined * 100, 1),
                "source_index": best_src_idx,
                "severity": _severity(best_combined),
            }
        )

    # ---------- overall score ----------
    # Formula: 60% × p75 + 40% × mean
    # Extra rule: if ANY sentence scores ≥90 % (near-verbatim), pull overall
    # score up to at least 60 % — catches documents that copy one paragraph
    # verbatim inside otherwise original writing.
    if all_sentence_scores:
        p75   = float(np.percentile(all_sentence_scores, 75)) * 100
        mean_ = float(np.mean(all_sentence_scores)) * 100
        overall = 0.60 * p75 + 0.40 * mean_
        max_sent = max(all_sentence_scores) * 100
        if max_sent >= 90.0:
            overall = max(overall, 60.0)
        elif max_sent >= 75.0:
            overall = max(overall, overall * 1.15)  # 15 % boost
    else:
        overall = 0.0

    # Build source summary
    source_summary = []
    for idx, doc in enumerate(source_documents):
        max_score = 0.0
        match_count = 0
        for sr in sentence_results:
            if sr["source_index"] == idx:
                max_score = max(max_score, sr["score"])
                if sr["score"] > 15:
                    match_count += 1
        source_summary.append(
            {
                "index": idx,
                "title": doc.get("title", "Unknown"),
                "url": doc.get("url", ""),
                "source_type": doc.get("source_type", "unknown"),
                "max_similarity": round(max_score, 1),
                "doi": doc.get("doi", ""),
                "matching_sentences": match_count,
            }
        )

    source_summary.sort(key=lambda x: x["max_similarity"], reverse=True)

    return {
        "overall_score": round(overall, 1),
        "sentences": sentence_results,
        "paragraphs": paragraph_results,
        "sources": source_summary,
        "sentence_count": len(sentences),
        "paragraph_count": len(paragraphs),
    }


def _severity(score: float) -> str:
    if score >= 0.60:
        return "high"
    elif score >= 0.30:
        return "medium"
    return "low"
