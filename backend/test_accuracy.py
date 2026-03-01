"""
test_accuracy.py – Accuracy evaluation for the plagiarism engine.

Tests the similarity engine against carefully designed ground-truth cases
and reports precision, recall, F1, and per-scenario scores.

Run:
    python test_accuracy.py
"""

import sys
import textwrap
from typing import List, Tuple, Dict, Any

# ---------------------------------------------------------------------------
# Import the engine (must be run from the backend directory)
# ---------------------------------------------------------------------------
try:
    from engine import (
        analyse_text,
        combined_score,
        containment_score,
        word_ngram_similarity,
        char_ngram_similarity,
        batch_tfidf_cosine,
        clean_text,
        tokenize_sentences,
    )
except ImportError as e:
    print(f"ERROR: Could not import engine.py — are you in the backend/ directory?\n{e}")
    sys.exit(1)

# ============================================================
# ANSI colours
# ============================================================
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BLUE   = "\033[94m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


def col(text, colour):
    return f"{colour}{text}{RESET}"


# ============================================================
# Ground-truth test cases
# Label: "plagiarised" (True) or "original" (False)
# Each case provides an input text and a mock source document.
# ============================================================

SOURCE_WIKI_DNA = {
    "title": "DNA replication",
    "abstract": (
        "DNA replication is the biological process of producing two identical replicas "
        "of DNA from one original DNA molecule. DNA replication occurs in all living "
        "organisms acting as the most essential part for biological inheritance. The cell "
        "possesses the distinctive property of division, which makes replication of DNA "
        "essential. The double-stranded structure of DNA provides a simple mechanism for "
        "DNA replication by separating the two strands through unwinding of the double helix."
    ),
    "url": "https://en.wikipedia.org/wiki/DNA_replication",
    "source_type": "wikipedia",
}

SOURCE_ML_PAPER = {
    "title": "Deep learning for image recognition using convolutional neural networks",
    "abstract": (
        "Convolutional neural networks (CNNs) have revolutionized image recognition tasks. "
        "Modern CNN architectures such as ResNet and VGG achieve human-level performance on "
        "benchmark datasets. The key innovation is the use of convolutional layers that "
        "automatically learn spatial hierarchies of features from raw pixel data. "
        "Training deep networks requires large labeled datasets and significant computational "
        "resources, typically leveraging GPU acceleration."
    ),
    "url": "https://example.com/cnn-paper",
    "source_type": "semantic_scholar",
}

SOURCE_CLIMATE = {
    "title": "Climate change and global warming trends",
    "abstract": (
        "Global average temperatures have risen by approximately 1.1 degrees Celsius since "
        "pre-industrial times. This warming is primarily caused by the emission of greenhouse "
        "gases such as carbon dioxide and methane from human activities including fossil fuel "
        "burning and deforestation. Rising sea levels, more frequent extreme weather events, "
        "and loss of biodiversity are among the observed consequences of climate change."
    ),
    "url": "https://example.com/climate",
    "source_type": "crossref",
}

# ====================================================================
# Define test cases: (name, input_text, source_docs, is_plagiarised)
# ====================================================================

CASES: List[Tuple[str, str, List[Dict], bool, str]] = [
    # ------------------------------------------------------------------
    # 1. EXACT COPY – should score very high (>70%)
    # ------------------------------------------------------------------
    (
        "Exact copy",
        (
            "DNA replication is the biological process of producing two identical replicas "
            "of DNA from one original DNA molecule. The double-stranded structure of DNA "
            "provides a simple mechanism for DNA replication by separating the two strands "
            "through unwinding of the double helix."
        ),
        [SOURCE_WIKI_DNA],
        True,
        "score >= 70",
    ),

    # ------------------------------------------------------------------
    # 2. LIGHT PARAPHRASE – synonyms/word order changed, same facts
    # should score medium-high (~40-70%)
    # ------------------------------------------------------------------
    (
        "Light paraphrase",
        (
            "The process of DNA replication produces two identical copies from a single "
            "original molecule. The helical double-strand structure allows replication to "
            "occur by unwinding and separating the complementary strands."
        ),
        [SOURCE_WIKI_DNA],
        True,
        "score >= 35",
    ),

    # ------------------------------------------------------------------
    # 3. HEAVY PARAPHRASE – mostly reformulated but same topic/facts
    # should score lower (~20-45%)
    # ------------------------------------------------------------------
    (
        "Heavy paraphrase",
        (
            "When cells need to divide, they must first duplicate their genetic material. "
            "The spiral-ladder shape of the genetic molecule makes this possible: the two "
            "sides are pulled apart and each side becomes a template to build a new partner strand."
        ),
        [SOURCE_WIKI_DNA],
        True,
        "score >= 15",
    ),

    # ------------------------------------------------------------------
    # 4. COMPLETELY ORIGINAL – different topic, should score very low (<15%)
    # ------------------------------------------------------------------
    (
        "Completely original (different topic)",
        (
            "The history of Renaissance art in 15th-century Florence is marked by a shift "
            "toward humanism and naturalistic representation. Artists like Botticelli and "
            "Leonardo da Vinci broke from the rigid Byzantine style to explore perspective "
            "and anatomy in unprecedented ways."
        ),
        [SOURCE_WIKI_DNA, SOURCE_ML_PAPER],
        False,
        "score < 15",
    ),

    # ------------------------------------------------------------------
    # 5. SAME TOPIC, ORIGINAL WRITING – about DNA but using own words
    # should NOT be flagged as plagiarised (<25%)
    # ------------------------------------------------------------------
    (
        "Same topic, original writing",
        (
            "Every time a cell reproduces, it must pass its complete set of instructions "
            "to its offspring. This requires copying the genetic blueprint with remarkable "
            "fidelity. Enzymes called helicases unzip the DNA strand, and polymerases "
            "synthesise new complementary strands."
        ),
        [SOURCE_WIKI_DNA],
        False,
        "score < 30",
    ),

    # ------------------------------------------------------------------
    # 6. PARTIAL COPY – 50% copied, 50% original
    # ------------------------------------------------------------------
    (
        "Partial copy (50/50)",
        (
            "Convolutional neural networks have transformed the field of computer vision. "
            # This second sentence is verbatim from SOURCE_ML_PAPER
            "Modern CNN architectures such as ResNet and VGG achieve human-level performance "
            "on benchmark datasets."
            # Original content below
            " However, recent transformer-based models like Vision Transformers (ViT) are "
            "increasingly competitive and require less inductive bias about spatial locality."
        ),
        [SOURCE_ML_PAPER],
        True,
        "score >= 30",
    ),

    # ------------------------------------------------------------------
    # 7. DIRECT QUOTE – single sentence lifted verbatim
    # ------------------------------------------------------------------
    (
        "Single verbatim sentence",
        (
            "Global average temperatures have risen by approximately 1.1 degrees Celsius "
            "since pre-industrial times."
        ),
        [SOURCE_CLIMATE],
        True,
        "score >= 60",
    ),

    # ------------------------------------------------------------------
    # 8. UNRELATED TEXT AGAINST SUBJECT-MATTER SOURCE
    # ------------------------------------------------------------------
    (
        "Unrelated text vs climate source",
        (
            "The Pythagorean theorem states that in a right-angled triangle the square of "
            "the hypotenuse equals the sum of the squares of the other two sides. This "
            "fundamental result of Euclidean geometry has applications throughout mathematics."
        ),
        [SOURCE_CLIMATE],
        False,
        "score < 15",
    ),

    # ------------------------------------------------------------------
    # 9. SENTENCE SHUFFLED – same sentences in different order + added filler
    # ------------------------------------------------------------------
    (
        "Shuffled + filler sentences",
        (
            "It is worth noting that scientific research has long examined these phenomena. "
            "Rising sea levels, more frequent extreme weather events, and loss of biodiversity "
            "are among the observed consequences of climate change. "
            "Many experts agree that urgent action is required to address this global challenge. "
            "This warming is primarily caused by the emission of greenhouse gases such as "
            "carbon dioxide and methane from human activities including fossil fuel burning "
            "and deforestation."
        ),
        [SOURCE_CLIMATE],
        True,
        "score >= 50",
    ),

    # ------------------------------------------------------------------
    # 10. NUMERICAL CHANGES ONLY – same text but numbers/proper nouns changed
    # ------------------------------------------------------------------
    (
        "Numbers/names changed only",
        (
            "Deep learning for video understanding using recurrent neural networks has "
            "transformed sequence modelling tasks. "
            "Modern RNN architectures such as LSTM and GRU achieve expert-level performance "
            "on benchmark datasets. "
            "The key innovation is the use of recurrent layers that automatically learn "
            "temporal hierarchies of features from raw audio data."
        ),
        [SOURCE_ML_PAPER],
        True,
        "score >= 35",
    ),
]


# ============================================================
# Evaluation helpers
# ============================================================

def evaluate_case(name, text, sources, expected_plagiarised, condition):
    result = analyse_text(text, sources)
    score = result["overall_score"]

    # Evaluate the condition string
    passed = eval(condition, {"score": score})

    # Binary classification at threshold 30%
    predicted_plagiarised = score >= 30.0
    tp = expected_plagiarised and predicted_plagiarised
    tn = (not expected_plagiarised) and (not predicted_plagiarised)
    fp = (not expected_plagiarised) and predicted_plagiarised
    fn = expected_plagiarised and (not predicted_plagiarised)

    return {
        "name": name,
        "score": score,
        "condition": condition,
        "passed": passed,
        "expected": expected_plagiarised,
        "predicted": predicted_plagiarised,
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "sentences": result["sentences"],
    }


# ============================================================
# Unit tests for individual similarity measures
# ============================================================

def run_unit_tests():
    print(col("\n══════════════════════════════════════════", BOLD))
    print(col("  UNIT TESTS: Individual Similarity Measures", BOLD))
    print(col("══════════════════════════════════════════\n", BOLD))

    tests = []

    # --- Exact copy → high scores on all measures ---
    a = "Convolutional neural networks have revolutionized image recognition tasks."
    b = "Convolutional neural networks have revolutionized image recognition tasks."
    cos = batch_tfidf_cosine(a, [b])[0]
    cont = containment_score(a, b)
    wjac = word_ngram_similarity(a, b)
    cjac = char_ngram_similarity(a, b)
    tests.append(("Exact copy – cosine",     cos  >= 0.90, f"{cos:.3f} (expect ≥0.90)"))
    tests.append(("Exact copy – containment",cont >= 0.90, f"{cont:.3f} (expect ≥0.90)"))
    tests.append(("Exact copy – word Jaccard",wjac >= 0.70, f"{wjac:.3f} (expect ≥0.70)"))
    tests.append(("Exact copy – char n-gram", cjac >= 0.80, f"{cjac:.3f} (expect ≥0.80)"))

    # --- Different sentences → low scores ---
    c = "The history of art in Florence is marked by a shift toward humanism."
    d = "DNA replication produces two identical molecules from one double helix."
    cos2 = batch_tfidf_cosine(c, [d])[0]
    cont2 = containment_score(c, d)
    tests.append(("Different text – cosine low",     cos2  < 0.20, f"{cos2:.3f} (expect <0.20)"))
    tests.append(("Different text – containment low", cont2 < 0.20, f"{cont2:.3f} (expect <0.20)"))

    # --- Short sentence contained in long source (containment >> Jaccard) ---
    short = "Rising sea levels are among the observed consequences of climate change."
    long_src = (
        "Global average temperatures have risen by 1.1°C since pre-industrial times. "
        "Rising sea levels, more frequent extreme weather events, and loss of biodiversity "
        "are among the observed consequences of climate change. Greenhouse gases are the primary cause."
    )
    cont3 = containment_score(short, long_src)
    wjac3 = word_ngram_similarity(short, long_src)
    tests.append(("Containment > Jaccard for short-in-long",
                  cont3 > wjac3,
                  f"containment={cont3:.3f} > jaccard={wjac3:.3f}"))

    # --- Lemmatisation: ran/run/running treated similarly ---
    s1 = "The algorithm ran on a large dataset."
    s2 = "The algorithm runs on large datasets."
    wjac4 = word_ngram_similarity(s1, s2)
    tests.append(("Lemmatisation: ran≈runs≈running",
                  wjac4 > 0.15,
                  f"word Jaccard={wjac4:.3f} (expect >0.15)"))

    # Print results
    passed = 0
    for name, ok, detail in tests:
        status = col("PASS", GREEN) if ok else col("FAIL", RED)
        print(f"  [{status}] {name}")
        print(f"         {detail}\n")
        if ok:
            passed += 1

    print(col(f"  Unit tests: {passed}/{len(tests)} passed\n", BOLD))
    return passed, len(tests)


# ============================================================
# Integration / scenario tests
# ============================================================

def run_scenario_tests():
    print(col("══════════════════════════════════════════", BOLD))
    print(col("  SCENARIO TESTS: End-to-End Ground Truth", BOLD))
    print(col("══════════════════════════════════════════\n", BOLD))

    results = []
    for (name, text, sources, expected, condition) in CASES:
        r = evaluate_case(name, text, sources, expected, condition)
        results.append(r)

        score_col = (
            col(f"{r['score']:.1f}%", RED) if r['score'] >= 60
            else col(f"{r['score']:.1f}%", YELLOW) if r['score'] >= 30
            else col(f"{r['score']:.1f}%", GREEN)
        )
        status = col("PASS", GREEN) if r["passed"] else col("FAIL", RED)

        expected_label = col("plagiarised", RED) if r["expected"] else col("original", GREEN)
        predicted_label = col("plagiarised", RED) if r["predicted"] else col("original", GREEN)
        match = "✓" if r["expected"] == r["predicted"] else "✗"

        print(f"  [{status}] {r['name']}")
        print(f"         Score: {score_col}  |  Condition: {r['condition']}")
        print(f"         Expected: {expected_label} → Predicted: {predicted_label} {match}")

        # Show top-scoring sentence
        if r["sentences"]:
            top = max(r["sentences"], key=lambda s: s["score"])
            if top["score"] > 0:
                snippet = top["text"][:80] + ("…" if len(top["text"]) > 80 else "")
                print(f"         Top sentence ({top['score']:.1f}%): \"{snippet}\"")
        print()

    # ── metrics ──────────────────────────────────────────────────────
    tp = sum(r["tp"] for r in results)
    tn = sum(r["tn"] for r in results)
    fp = sum(r["fp"] for r in results)
    fn = sum(r["fn"] for r in results)

    precision  = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall     = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1         = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy   = (tp + tn) / len(results) if results else 0.0
    cond_pass  = sum(r["passed"] for r in results)

    print(col("══════════════════════════════════════════", BOLD))
    print(col("  RESULTS SUMMARY", BOLD))
    print(col("══════════════════════════════════════════", BOLD))
    print(f"\n  Condition checks passed : {cond_pass}/{len(CASES)}")
    print(f"  Classification accuracy : {col(f'{accuracy*100:.1f}%', BOLD)}  (threshold 30%)")
    print(f"  Precision               : {precision*100:.1f}%")
    print(f"  Recall                  : {recall*100:.1f}%")
    print(f"  F1 score                : {f1*100:.1f}%")
    print(f"\n  Confusion matrix:")
    print(f"    TP (correctly flagged)    : {tp}")
    print(f"    TN (correctly cleared)    : {tn}")
    print(f"    FP (false alarm)          : {fp}")
    print(f"    FN (missed plagiarism)    : {fn}")

    return results


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    print(col("\n╔══════════════════════════════════════════════╗", BOLD))
    print(col("║   PlagiarismCheck — Accuracy Test Suite      ║", BOLD))
    print(col("╚══════════════════════════════════════════════╝", BOLD))

    u_pass, u_total = run_unit_tests()
    s_results = run_scenario_tests()

    s_pass = sum(r["passed"] for r in s_results)
    overall_pass = u_pass + s_pass
    overall_total = u_total + len(s_results)

    grade = "A" if overall_pass/overall_total >= 0.85 else \
            "B" if overall_pass/overall_total >= 0.70 else \
            "C" if overall_pass/overall_total >= 0.55 else "D"

    grade_col = GREEN if grade in ("A",) else YELLOW if grade in ("B", "C") else RED

    print(col("\n══════════════════════════════════════════", BOLD))
    print(col("  OVERALL RESULT", BOLD))
    print(col("══════════════════════════════════════════", BOLD))
    print(f"\n  Total checks : {overall_pass}/{overall_total} passed")
    print(f"  Engine grade : {col(grade, grade_col+BOLD)}\n")
    print(col("  What the grade means:", BOLD))
    print("  A = Excellent (≥85%)  — suitable for production use")
    print("  B = Good      (≥70%)  — reliable, minor edge cases")
    print("  C = Fair      (≥55%)  — catches major plagiarism, misses paraphrases")
    print("  D = Poor      (<55%)  — needs improvement\n")
